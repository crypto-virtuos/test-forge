package main

import (
	"bytes"
	"database/sql"
	"encoding/json"
	"errors"
	"net/http/httptest"
	"os"
	"path/filepath"
	"testing"
)

func testDB(t *testing.T) Store {
	t.Helper()
	driver, dsn := "sqlite3", filepath.Join(t.TempDir(), "test.db")
	if v := os.Getenv("TF_TEST_MYSQL_DSN"); v != "" {
		driver, dsn = "mysql", v
	}
	s, e := openStore(driver, dsn)
	if e != nil {
		t.Fatal(e)
	}
	t.Cleanup(func() { s.Close() })
	return s
}
func TestScheduleSnapshot(t *testing.T) {
	s := testDB(t)
	item := Task{Name: "撤单", Kind: "api", Every: 10, Config: json.RawMessage(`{"api":[]}`)}
	id, e := s.save(item)
	if e != nil {
		t.Fatal(e)
	}
	taskList, e := s.tasks()
	if e != nil {
		t.Fatal(e)
	}
	now := taskList[0].Next
	if e = s.schedule(now - 1); e != nil {
		t.Fatal(e)
	}
	var n int
	count := func(expected int) {
		if e := s.QueryRow("SELECT COUNT(*) FROM runs WHERE task_id=?", id).Scan(&n); e != nil || n != expected {
			t.Fatalf("count %d want %d: %v", n, expected, e)
		}
	}
	count(0)
	for _, at := range []int64{now, now, now + 10} {
		if e = s.schedule(at); e != nil {
			t.Fatal(e)
		}
	}
	count(1)
	if _, e = s.enqueue(id, "manual", now); !errors.Is(e, busy) {
		t.Fatal(e)
	}
	item.ID = id
	item.Name = "新名称"
	item.Every = 0
	if _, e = s.save(item); e != nil {
		t.Fatal(e)
	}
	if _, e = s.Exec("UPDATE runs SET status='passed' WHERE task_id=?", id); e != nil {
		t.Fatal(e)
	}
	if e = s.schedule(now + 20); e != nil {
		t.Fatal(e)
	}
	count(1)
	list, e := s.history(0)
	if e != nil {
		t.Fatal(e)
	}
	rid, e := s.enqueue(list[0].ID, "retry", now+30)
	if e != nil {
		t.Fatal(e)
	}
	report, e := s.history(rid)
	if e != nil || report[0].Name != "撤单" || report[0].Source != "retry" {
		t.Fatalf("%+v %v", report, e)
	}
	if _, e = s.Exec("UPDATE runs SET status='passed' WHERE id=?", rid); e != nil {
		t.Fatal(e)
	}
	if _, e = s.enqueue(0, "manual", 0); !errors.Is(e, sql.ErrNoRows) {
		t.Fatal(e)
	}
}
func TestRoutes(t *testing.T) {
	s := testDB(t)
	r := route(s, "test", []Task{{Kind: "spot"}})
	for _, tc := range []struct {
		origin string
		period string
		code   int
	}{{"https://example.org", "0", 403}, {"http://localhost:8716", "3", 400}, {"http://localhost:8716", "15", 200}} {
		body := []byte(`{"name":"测试","kind":"spot","config":{"spot":[]},"every":` + tc.period + "}")
		req := httptest.NewRequest("POST", "http://localhost:8716/api/tasks", bytes.NewReader(body))
		req.Header.Set("Origin", tc.origin)
		req.Header.Set("X-TestForge", "1")
		w := httptest.NewRecorder()
		r.ServeHTTP(w, req)
		if w.Code != tc.code {
			t.Fatalf("%d %s", w.Code, w.Body.String())
		}
	}
}
func TestRecovery(t *testing.T) {
	dsn := filepath.Join(t.TempDir(), "restart.db")
	s, e := openStore("sqlite3", dsn)
	if e != nil {
		t.Fatal(e)
	}
	_, e = s.Exec("INSERT INTO runs(task_id,name,kind,config,origin,status,created) VALUES(1,'x','api','{}','timer','running',0)")
	if e != nil {
		t.Fatal(e)
	}
	s.Close()
	s, e = openStore("sqlite3", dsn)
	if e != nil {
		t.Fatal(e)
	}
	defer s.Close()
	rows, e := s.history(1)
	if e != nil || len(rows) != 1 || rows[0].Status != "error" {
		t.Fatal(rows, e)
	}
}
