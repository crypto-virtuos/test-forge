package main

import (
	"bytes"
	"context"
	"database/sql"
	"encoding/json"
	"errors"
	"flag"
	"github.com/gin-gonic/gin"
	"log"
	"net"
	"net/http"
	"net/url"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"syscall"
	"time"
)

type Check struct {
	Name   string   `json:"name"`
	Errors []string `json:"errors"`
}

func python() string {
	if v := os.Getenv("TF_PYTHON"); v != "" {
		return v
	}
	return "python3"
}
func execute(kind, config string) (status string, passed, total int, body string) {
	ctx, cancel := context.WithTimeout(context.Background(), 90*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, python(), "-m", "platforms.worker", kind)
	cmd.SysProcAttr = &syscall.SysProcAttr{Setpgid: true}
	cmd.Cancel = func() error { return syscall.Kill(-cmd.Process.Pid, syscall.SIGKILL) }
	cmd.Stdin = strings.NewReader(config)
	data, e := cmd.Output()
	var rows []Check
	if e != nil || len(data) > 2<<20 || json.Unmarshal(data, &rows) != nil || len(rows) == 0 {
		msg := "执行器异常，请检查 Python 环境与输入"
		if ctx.Err() != nil {
			msg = "执行超过 90 秒，已终止"
		}
		b, _ := json.Marshal([]Check{{"执行失败", []string{msg}}})
		return "error", 0, 1, string(b)
	}
	status = "passed"
	for _, row := range rows {
		if len(row.Errors) > 0 {
			status = "failed"
		} else {
			passed++
		}
	}
	return status, passed, len(rows), string(data)
}
func (s Store) work() error {
	var id, task int64
	var kind, config, origin string
	e := s.QueryRow("SELECT id,kind,config,task_id,origin FROM runs WHERE status='queued' ORDER BY id LIMIT 1").Scan(&id, &kind, &config, &task, &origin)
	if errors.Is(e, sql.ErrNoRows) {
		return nil
	}
	if e != nil {
		return e
	}
	if kind == "inspect" || kind == "httpcheck" {
		config, e = s.monitorInput(id, task, origin, kind, config)
		if e != nil {
			return e
		}
	}
	r, e := s.Exec("UPDATE runs SET status='running' WHERE id=? AND status='queued'", id)
	if e != nil {
		return e
	}
	if n, _ := r.RowsAffected(); n == 0 {
		return nil
	}
	start := time.Now()
	status, passed, total, b := execute(kind, config)
	_, e = s.Exec("UPDATE runs SET status=?,passed=?,total=?,duration=?,result=? WHERE id=?", status, passed, total, time.Since(start).Milliseconds(), b, id)
	return e
}
func fail(c *gin.Context, e error) {
	switch {
	case errors.Is(e, sql.ErrNoRows):
		c.JSON(404, gin.H{"error": "记录不存在"})
	case errors.Is(e, busy):
		c.JSON(409, gin.H{"error": e.Error()})
	default:
		log.Print(e)
		c.JSON(500, gin.H{"error": "数据库操作失败"})
	}
}
func route(s Store, driver string, templates []Task) *gin.Engine {
	gin.SetMode(gin.ReleaseMode)
	r := gin.New()
	r.Use(gin.Recovery())
	r.Use(func(c *gin.Context) {
		h, _, _ := net.SplitHostPort(c.Request.Host)
		if h != "localhost" && h != "127.0.0.1" && h != "[::1]" && h != "::1" {
			c.AbortWithStatus(403)
			return
		}
		c.Header("X-Frame-Options", "DENY")
		if c.Request.Method != "GET" {
			origin, e := url.Parse(c.GetHeader("Origin"))
			if e != nil || origin.Host != "" && origin.Host != c.Request.Host || c.GetHeader("X-TestForge") != "1" {
				c.AbortWithStatus(403)
				return
			}
		}
		c.Next()
	})
	r.GET("/", func(c *gin.Context) { c.File("dashboard/web/dist/index.html") })
	r.Static("/assets", "dashboard/web/dist/assets")
	r.GET("/health", func(c *gin.Context) {
		if s.Ping() != nil {
			c.Status(503)
			return
		}
		c.JSON(200, gin.H{"ok": true})
	})
	r.GET("/api/machine", func(c *gin.Context) {
		ctx, cancel := context.WithTimeout(c.Request.Context(), 6*time.Second)
		defer cancel()
		args := []string{"-m", "platforms.machine"}
		if c.Query("fleet") == "1" {
			args = append(args, "--fleet")
		}
		b, err := exec.CommandContext(ctx, python(), args...).Output()
		if err != nil || !json.Valid(b) {
			c.JSON(503, gin.H{"error": "未能采集执行节点，请检查 psutil 和 TF_PYTHON"})
			return
		}
		c.Header("Cache-Control", "no-store")
		c.Data(200, "application/json; charset=utf-8", b)
	})
	r.GET("/api/overview", func(c *gin.Context) {
		ts, e := s.tasks()
		if e != nil {
			fail(c, e)
			return
		}
		rs, e := s.history(0)
		if e != nil {
			fail(c, e)
			return
		}
		c.Header("Cache-Control", "no-store")
		c.JSON(200, gin.H{"tasks": ts, "runs": rs, "templates": templates, "driver": driver})
	})
	id := func(c *gin.Context) int64 { x, _ := strconv.ParseInt(c.Param("id"), 10, 64); return x }
	r.GET("/api/runs/:id", func(c *gin.Context) {
		if id(c) <= 0 {
			fail(c, sql.ErrNoRows)
			return
		}
		rs, e := s.history(id(c))
		if e != nil {
			fail(c, e)
			return
		}
		if len(rs) == 0 {
			fail(c, sql.ErrNoRows)
			return
		}
		c.JSON(200, rs[0])
	})
	r.POST("/api/tasks", func(c *gin.Context) {
		c.Request.Body = http.MaxBytesReader(c.Writer, c.Request.Body, 65536)
		var t Task
		if c.ShouldBindJSON(&t) != nil {
			c.JSON(400, gin.H{"error": "JSON 无效或任务超过 64 KiB"})
			return
		}
		allowed := false
		for _, v := range templates {
			if v.Kind == t.Kind {
				allowed = true
			}
		}
		t.Name = strings.TrimSpace(t.Name)
		if !allowed || len(t.Name) == 0 || len([]rune(t.Name)) > 80 || !bytes.HasPrefix(bytes.TrimSpace(t.Config), []byte("{")) || t.Every != 0 && (t.Every < 10 || t.Every > 604800) {
			c.JSON(400, gin.H{"error": "请检查名称、类型、配置对象或调度周期（10 秒至 7 天）"})
			return
		}
		n, e := s.save(t)
		if e != nil {
			fail(c, e)
			return
		}
		c.JSON(200, gin.H{"id": n})
	})
	r.DELETE("/api/tasks/:id", func(c *gin.Context) {
		res, e := s.Exec("DELETE FROM tasks WHERE id=? AND NOT EXISTS (SELECT 1 FROM runs WHERE task_id=? AND status IN ('queued','running'))", id(c), id(c))
		if e != nil {
			fail(c, e)
			return
		}
		if n, _ := res.RowsAffected(); n == 0 {
			fail(c, busy)
			return
		}
		c.Status(204)
	})
	for path, src := range map[string]string{"/api/tasks/:id/run": "manual", "/api/runs/:id/retry": "retry"} {
		r.POST(path, func(c *gin.Context) {
			n, e := s.enqueue(id(c), src, time.Now().Unix())
			if e != nil {
				fail(c, e)
				return
			}
			c.JSON(202, gin.H{"id": n})
		})
	}
	return r
}
func main() {
	addr := flag.String("addr", "127.0.0.1:8716", "listen address")
	demo := flag.Bool("demo", false, "seed a fresh database with local examples")
	flag.Parse()
	listener, e := net.Listen("tcp", *addr)
	if e != nil {
		log.Fatal(e)
	}
	driver, dsn := "mysql", os.Getenv("TF_MYSQL_DSN")
	if dsn == "" {
		driver = "sqlite3"
		dsn = os.Getenv("TF_SQLITE")
		if dsn == "" {
			dsn = ".testforge/forge.db"
		}
		if e = os.MkdirAll(filepath.Dir(dsn), 0700); e != nil {
			log.Fatal(e)
		}
	}
	s, e := openStore(driver, dsn)
	if e != nil {
		log.Fatal(e)
	}
	defer s.Close()
	data, e := os.ReadFile("dashboard/templates.json")
	if e != nil {
		log.Fatal(e)
	}
	var templates []Task
	if e = json.Unmarshal(data, &templates); e != nil {
		log.Fatal(e)
	}
	if *demo {
		var n int
		if e = s.QueryRow("SELECT (SELECT COUNT(*) FROM tasks)+(SELECT COUNT(*) FROM runs)").Scan(&n); e != nil {
			log.Fatal(e)
		}
		if n == 0 {
			for _, t := range templates {
				if t.Kind == "app" || t.Kind == "load" || t.Kind == "httpcheck" {
					continue
				}
				id, e := s.save(t)
				if e != nil {
					log.Fatal(e)
				}
				if t.Kind == "api" || t.Kind == "spot" || t.Kind == "review" || t.Kind == "ws" {
					if _, e = s.enqueue(id, "demo", time.Now().Unix()); e != nil {
						log.Fatal(e)
					}
				}
			}
		}
	}
	go func() {
		for {
			if e := s.schedule(time.Now().Unix()); e != nil {
				log.Print(e)
			}
			time.Sleep(time.Second)
		}
	}()
	go func() {
		for {
			if e := s.work(); e != nil {
				log.Print(e)
			}
			time.Sleep(200 * time.Millisecond)
		}
	}()
	log.Printf("TestForge http://%s (%s)", *addr, driver)
	log.Fatal((&http.Server{Handler: route(s, driver, templates), ReadHeaderTimeout: 5 * time.Second}).Serve(listener))
}
