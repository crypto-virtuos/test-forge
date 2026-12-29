package main

import (
	"database/sql"
	"encoding/json"
	"errors"
)

// 将告警上下文传给执行器，保留原始快照以便复测。
func (s Store) monitorInput(run, task int64, origin, kind, config string) (string, error) {
	var cfg map[string]json.RawMessage
	if err := json.Unmarshal([]byte(config), &cfg); err != nil {
		return "", err
	}
	context := map[string]any{"task": task, "run": run, "retry": origin == "retry"}
	if origin != "retry" {
		var body string
		err := s.QueryRow("SELECT result FROM runs WHERE task_id=? AND kind=? AND id<? AND origin<>'retry' AND status IN ('passed','failed') ORDER BY id DESC LIMIT 1", task, kind, run).Scan(&body)
		if err != nil && !errors.Is(err, sql.ErrNoRows) {
			return "", err
		}
		var rows []struct {
			Monitor json.RawMessage `json:"monitor"`
		}
		if json.Unmarshal([]byte(body), &rows) == nil && len(rows) > 0 {
			context["previous"] = rows[0].Monitor
		}
	}
	raw, err := json.Marshal(context)
	if err != nil {
		return "", err
	}
	cfg["_monitor"] = raw
	data, err := json.Marshal(cfg)
	return string(data), err
}

func isMonitor(kind string) bool {
	switch kind {
	case "inspect", "httpcheck", "chain", "book", "ledger", "host":
		return true
	}
	return false
}
