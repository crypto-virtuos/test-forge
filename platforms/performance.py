"""只对临时本地 Mock 加压，保留 k6 汇总与每秒资源样本。"""
from datetime import datetime
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

from platforms.mock_server.server import mock_server

ROUTES = {"order": "/orders/O-101", "balance": "/balances/USDT", "health": "/health"}


def plan(cfg):
    mode = cfg.get("mode", "steady")
    count, seconds = cfg["vus"], cfg["seconds"]
    if type(count) is not int or type(seconds) is not int or not 1 <= count <= 20 or not 1 <= seconds <= 60:
        raise ValueError("并发 1–20 VU、持续 1–60 秒，均需整数")
    if cfg.get("route", "order") not in ROUTES:
        raise ValueError("只能使用内置只读接口")
    if mode == "steady":
        return [{"seconds": seconds, "vus": count}]
    if seconds < 6 or count < 2:
        raise ValueError("阶梯和突增至少需要 6 秒、2 VU")
    if mode == "step":
        half = max(1, count // 2)
        widths = [(1, 1), (1, half), ((seconds-3)//2, half), (1, count),
                  (seconds-3-(seconds-3)//2, count)]
    elif mode == "spike":
        widths = [(1, 1), (1, count), (seconds-4, count), (1, 1), (1, 1)]
    else:
        raise ValueError("模式仅支持 steady、step 和 spike")
    return [dict(seconds=s, vus=v) for s, v in widths]


def number(cfg, key, default, low, high):
    value = cfg.get(key, default)
    if type(value) not in (int, float) or not low <= value <= high:
        raise ValueError(f"{key} 需在 {low} 到 {high} 之间")
    return value


def preflight(cfg, host):
    checks = [("min_cores", host["cores"], "可用 CPU 核数"),
              ("min_ram", min(host["ram"], host["memory_limit"] or host["ram"]), "内存容量 GiB"),
              ("min_free", host["free"], "磁盘可用 GiB")]
    errors = []
    for key, actual, label in checks:
        required = number(cfg, key, 0, 0, 100000)
        if actual < required:
            errors.append(f"{label} 要求 ≥ {required}，实测 {actual}")
    return errors


def timeline(path, samples, durations=None):
    # 按第一个已完成请求对齐每秒时间桶，末桶可能不足一秒。
    start = None
    with path.open(encoding="utf8") as stream:
        for line in stream:
            event = json.loads(line)
            if event["type"] != "Point" or event["metric"] != "http_req_duration":
                continue
            data = event["data"]
            stamp = re.sub(r"\.(\d+)", lambda m: "." + m[1][:6].ljust(6, "0"), data["time"])
            ts = datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()
            if start is None:
                start = ts
            i = max(0, min(len(samples)-1, int(ts-start)))
            if durations is not None:
                durations.append(data["value"])
            samples[i].setdefault("latencies", []).append(data["value"])
    for s in samples:
        latencies = sorted(s.pop("latencies", []))
        s["count"] = len(latencies)
        s["p95"] = round(latencies[math.ceil(len(latencies)*0.95)-1], 3) if latencies else None
    return samples


def measure(k6, route, stages, collect=False):
    from platforms.machine import Sampler
    with mock_server() as url, tempfile.TemporaryDirectory() as tmp:
        summary, points = Path(tmp) / "report.json", Path(tmp) / "points.json"
        env = {"PATH": os.environ["PATH"], "HOME": tmp, "URL": url, "REPORT": str(summary),
               "PLAN": json.dumps(stages), "ROUTE": route, "K6_NO_USAGE_REPORT": "true"}
        args = [k6, "run", "--quiet", "--out", f"json={points}", "dashboard/load.js"]
        samples = []
        sampler = Sampler()
        start = time.monotonic()
        with subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env) as proc:
            try:
                while proc.poll() is None:
                    try:
                        proc.wait(timeout=1)
                    except subprocess.TimeoutExpired:
                        pass
                    elapsed = time.monotonic() - start
                    if elapsed > 73:
                        raise ValueError("k6 执行超时")
                    samples.append(dict(second=round(elapsed, 2), **sampler.sample()))
            finally:
                if proc.poll() is None:
                    proc.kill()
        if proc.returncode or not summary.exists() or not points.exists() or not samples:
            raise ValueError("k6 执行失败，请检查版本与运行路径")
        stats = json.loads(summary.read_text())
        stats["series"] = timeline(points, samples, stats.setdefault("durations", []) if collect else None)
        if sum(s["count"] for s in samples) != stats["requests"]:
            raise ValueError("分秒样本与 k6 汇总不一致")
        stats["cpu_peak"] = max(s["cpu"] for s in samples)
        stats["memory_peak"] = max(s["memory"] for s in samples)
        return stats


def insights(stats):
    notes = []
    for key, label, limit in (("cpu", "CPU", 85), ("memory", "内存", 90)):
        longest = streak = 0
        for sample in stats["series"]:
            streak = streak + 1 if sample[key] >= limit else 0
            longest = max(longest, streak)
        if longest >= 3:
            notes.append(f"{label} 占用连续 {longest} 个采样点达到 {limit}% 以上。"
                         "请核对后台进程和容器配额，再用同一负载复测。")
    if stats["requests"] >= 100 and stats["p99_ms"] >= max(10, 5 * stats["p50_ms"]):
        notes.append(f"P99 {stats['p99_ms']:.2f} ms，P50 {stats['p50_ms']:.2f} ms。"
                     "尾延迟差距较大，建议对照逐秒请求耗时、磁盘和 CPU 曲线。")
    if stats["failed"]:
        notes.append("有失败请求，先检查响应状态与超时，再评估吞吐量。")
    if stats["requests"] < 100:
        notes.append("本轮少于 100 次请求，P99 易受个别慢请求影响，建议延长测试。")
    return notes


def load(cfg, collect=False):
    if cfg.get("fleet") is True:
        from platforms.fleet import distribute
        return distribute(cfg)
    from platforms.machine import machine
    stages = plan(cfg)
    limit = number(cfg, "p95_ms", 200, 0.001, 10000)
    min_rate = number(cfg, "min_rps", 0, 0, 100000)
    failure_limit = number(cfg, "max_fail_pct", 0, 0, 100)
    host = machine()
    route = ROUTES[cfg.get("route", "order")]
    meta = dict(machine=host, stages=stages, route=route, mode=cfg.get("mode", "steady"))
    errors = preflight(cfg, host)
    if errors:
        return [{"name": "硬件预检未通过 · 未施压", "errors": errors, "detail": meta}]
    k6 = os.getenv("TF_K6") or shutil.which("k6")
    if not k6:
        raise ValueError("未安装 k6，请配置 TF_K6")
    stats = measure(k6, route, stages, collect)
    stats.update(meta)
    stats["insights"] = insights(stats)
    if stats["requests"] == 0:
        errors.append("未采集到请求")
    if stats["p95_ms"] > limit:
        errors.append(f"P95 {stats['p95_ms']:.3f} ms 超过 {limit} ms")
    if stats["rps"] < min_rate:
        errors.append(f"吞吐量 {stats['rps']:.2f} RPS 低于 {min_rate}")
    if stats["failed"] * 100 > failure_limit:
        errors.append(f"失败率 {stats['failed']:.2%} 超过 {failure_limit}%")
    return [{"name": f"只读负载 · {cfg['vus']} VU / {cfg['seconds']}s", "detail": stats, "errors": errors}]
