package main

import (
	"database/sql"
	"encoding/json"
	"errors"
	"fmt"
	"time"

	_ "github.com/go-sql-driver/mysql"
	_ "github.com/mattn/go-sqlite3"
)

type Task struct {
	ID     int64           `json:"id"`
	Name   string          `json:"name"`
	Kind   string          `json:"kind"`
	Config json.RawMessage `json:"config"`
	Every  int64           `json:"every"`
	Next   int64           `json:"next"`
}
type Run struct {
	ID       int64           `json:"id"`
	TaskID   int64           `json:"taskId"`
	Name     string          `json:"name"`
	Kind     string          `json:"kind"`
	Source   string          `json:"source"`
	Status   string          `json:"status"`
	Created  int64           `json:"created"`
	Duration int64           `json:"duration"`
	Passed   int             `json:"passed"`
	Total    int             `json:"total"`
	Config   json.RawMessage `json:"config,omitempty"`
	Result   json.RawMessage `json:"result,omitempty"`
}
type Store struct{ *sql.DB }

func openStore(driver, dsn string) (Store, error) {
	db, err := sql.Open(driver, dsn)
	if err != nil {
		return Store{}, err
	}
	db.SetMaxOpenConns(1)
	pk := "INTEGER PRIMARY KEY AUTOINCREMENT"
	if driver == "mysql" {
		pk = "BIGINT PRIMARY KEY AUTO_INCREMENT"
	}
	for _, q := range []string{
		`CREATE TABLE IF NOT EXISTS tasks (id ` + pk + `, name VARCHAR(120) NOT NULL, kind VARCHAR(24) NOT NULL, config MEDIUMTEXT NOT NULL, period INTEGER NOT NULL, next_at BIGINT NOT NULL)`,
		`CREATE TABLE IF NOT EXISTS runs (id ` + pk + `, task_id BIGINT NOT NULL, name VARCHAR(120) NOT NULL, kind VARCHAR(24) NOT NULL, config MEDIUMTEXT NOT NULL, origin VARCHAR(16) NOT NULL, status VARCHAR(16) NOT NULL, created BIGINT NOT NULL, duration BIGINT DEFAULT 0, passed INTEGER DEFAULT 0, total INTEGER DEFAULT 0, result MEDIUMTEXT)`,
		`UPDATE runs SET status='error',result='[{"name":"服务重启","errors":["上次执行意外中断，请复核后重跑"]}]', total=1 WHERE status='running'`,
	} {
		if _, err = db.Exec(q); err != nil {
			db.Close()
			return Store{}, err
		}
	}
	return Store{db}, nil
}
func (s Store) save(t Task) (int64, error) {
	next := int64(0)
	if t.Every > 0 {
		next = time.Now().Unix() + t.Every
	}
	if t.ID == 0 {
		r, e := s.Exec("INSERT INTO tasks(name,kind,config,period,next_at) VALUES(?,?,?,?,?)", t.Name, t.Kind, string(t.Config), t.Every, next)
		if e != nil {
			return 0, e
		}
		return r.LastInsertId()
	}
	var id int64
	if e := s.QueryRow("SELECT id FROM tasks WHERE id=?", t.ID).Scan(&id); e != nil {
		return 0, e
	}
	_, e := s.Exec("UPDATE tasks SET name=?,kind=?,config=?,period=?,next_at=? WHERE id=?", t.Name, t.Kind, string(t.Config), t.Every, next, t.ID)
	return t.ID, e
}
func (s Store) tasks() ([]Task, error) {
	rows, e := s.Query("SELECT id,name,kind,config,period,next_at FROM tasks ORDER BY id DESC")
	if e != nil {
		return nil, e
	}
	defer rows.Close()
	list := []Task{}
	for rows.Next() {
		var t Task
		var c string
		if e = rows.Scan(&t.ID, &t.Name, &t.Kind, &c, &t.Every, &t.Next); e != nil {
			return nil, e
		}
		t.Config = json.RawMessage(c)
		list = append(list, t)
	}
	return list, rows.Err()
}

const runFields = "id,task_id,name,kind,origin,status,created,duration,passed,total"

func (s Store) history(id int64) ([]Run, error) {
	q := "SELECT " + runFields + ",NULL,NULL FROM runs ORDER BY id DESC LIMIT 100"
	if id > 0 {
		q = fmt.Sprintf("SELECT %s,config,result FROM runs WHERE id=%d", runFields, id)
	}
	rows, e := s.Query(q)
	if e != nil {
		return nil, e
	}
	defer rows.Close()
	list := []Run{}
	for rows.Next() {
		var r Run
		var c, b []byte
		if e = rows.Scan(&r.ID, &r.TaskID, &r.Name, &r.Kind, &r.Source, &r.Status, &r.Created, &r.Duration, &r.Passed, &r.Total, &c, &b); e != nil {
			return nil, e
		}
		r.Config = c
		r.Result = b
		list = append(list, r)
	}
	return list, rows.Err()
}

var busy = errors.New("该任务正在排队或执行")

func (s Store) enqueue(id int64, source string, now int64) (int64, error) {
	tx, e := s.Begin()
	if e != nil {
		return 0, e
	}
	defer tx.Rollback()
	var tid, period, next int64
	var name, kind, c string
	if source == "retry" {
		e = tx.QueryRow("SELECT task_id,name,kind,config FROM runs WHERE id=?", id).Scan(&tid, &name, &kind, &c)
	} else {
		e = tx.QueryRow("SELECT id,name,kind,config,period,next_at FROM tasks WHERE id=?", id).Scan(&tid, &name, &kind, &c, &period, &next)
	}
	if e != nil {
		return 0, e
	}
	if source == "timer" {
		if period == 0 || next > now {
			return 0, nil
		}
		if _, e = tx.Exec("UPDATE tasks SET next_at=? WHERE id=?", now+period, tid); e != nil {
			return 0, e
		}
	}
	var count int
	if e = tx.QueryRow("SELECT COUNT(*) FROM runs WHERE task_id=? AND status IN ('queued','running')", tid).Scan(&count); e != nil {
		return 0, e
	}
	if count > 0 {
		if source == "timer" {
			return 0, tx.Commit()
		}
		return 0, busy
	}
	r, e := tx.Exec("INSERT INTO runs(task_id,name,kind,config,origin,status,created) VALUES(?,?,?,?,?,'queued',?)", tid, name, kind, c, source, now)
	if e != nil {
		return 0, e
	}
	rid, e := r.LastInsertId()
	if e != nil {
		return 0, e
	}
	return rid, tx.Commit()
}
func (s Store) schedule(now int64) error {
	rows, e := s.Query("SELECT id FROM tasks WHERE period>0 AND next_at<=?", now)
	if e != nil {
		return e
	}
	var ids []int64
	for rows.Next() {
		var id int64
		if e = rows.Scan(&id); e != nil {
			rows.Close()
			return e
		}
		ids = append(ids, id)
	}
	rows.Close()
	if e = rows.Err(); e != nil {
		return e
	}
	for _, id := range ids {
		if _, e = s.enqueue(id, "timer", now); e != nil && !errors.Is(e, sql.ErrNoRows) {
			return e
		}
	}
	return nil
}
