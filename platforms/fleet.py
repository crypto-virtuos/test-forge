"""仅向运维预注册的 SSH 别名分发内置只读负载。"""
from concurrent.futures import ThreadPoolExecutor
import json
import math
import os
import re
import subprocess
import sys
import time

from platforms.performance import plan, preflight, number


def registry():
    peers = os.getenv("TF_LOAD_HOSTS", "").split()
    if not peers:
        return {"local-a": None, "local-b": None}
    if not 2 <= len(set(peers)) == len(peers) <= 4 or not all(
            re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,62}", p) for p in peers):
        raise ValueError("TF_LOAD_HOSTS 需要 2–4 个不同的 SSH 别名")
    return dict(zip(peers, peers))


def invoke(peer, config=None):
    module = "platforms.fleet" if config else "platforms.machine"
    cmd = [sys.executable, "-m", module]
    if peer:
        cmd = ["ssh", "-T", "-oBatchMode=yes", "-oStrictHostKeyChecking=yes",
               "-oConnectTimeout=3", peer,
               "cd ~/test-forge && TF_K6=$PWD/.testforge/k6 .venv/bin/python -m " + module]
    try:
        result = subprocess.run(cmd, input=json.dumps(config), text=True, capture_output=True,
                                timeout=80 if config else 5, check=True)
        payload = json.loads(result.stdout)
        if config:
            if not isinstance(payload, dict) or not isinstance(payload.get("errors"), list):
                raise ValueError
        elif not isinstance(payload, dict) or not {"cores", "ram", "free", "memory_limit"} <= payload.keys():
            raise ValueError
        return payload
    except (OSError, subprocess.SubprocessError, ValueError):
        return {"errors": ["节点连接、执行或响应异常"]}


def probe(item):
    name, peer = item
    start = time.monotonic()
    data = invoke(peer)
    return dict(name=name, local=peer is None, online="errors" not in data,
                host=data if "errors" not in data else None,
                elapsed=round((time.monotonic() - start) * 1000))


def heartbeat(peers):
    with ThreadPoolExecutor(len(peers)) as pool:
        return list(pool.map(probe, peers.items()))


def split(cfg, n):
    plan(cfg)
    share, rest = divmod(cfg["vus"], n)
    if share < (1 if cfg.get("mode", "steady") == "steady" else 2):
        raise ValueError("每节点恒定至少 1 VU，阶梯和突增至少 2 VU")
    allowed = ("seconds", "mode", "route", "min_cores", "min_ram", "min_free")
    payload = {k: cfg[k] for k in allowed if k in cfg}
    return [dict(payload, fleet=False, vus=share + int(i < rest), min_rps=0, max_fail_pct=100,
                 p95_ms=10000) for i in range(n)]


def aggregate(nodes):
    durations = []
    failed = 0
    rate = 0
    for node in nodes:
        stats = node["stats"]
        points = stats.pop("durations", [])
        if not points or len(points) != stats["requests"]:
            raise ValueError("节点请求样本不完整")
        durations.extend(points)
        failed += round(stats["failed"] * len(points))
        rate += stats["rps"]
    durations.sort()
    n = len(durations)
    return dict(requests=n, rps=rate, failed=failed/n, avg_ms=sum(durations)/n,
                max_ms=durations[-1], **{f"p{q}_ms": durations[math.ceil(q*n/100)-1]
                                         for q in (50, 90, 95, 99)})


def distribute(cfg):
    peers = registry()
    jobs = split(cfg, len(peers))
    limit = number(cfg, "p95_ms", 200, 0.001, 10000)
    minimum = number(cfg, "min_rps", 0, 0, 100000)
    failures = number(cfg, "max_fail_pct", 0, 0, 100)
    nodes = heartbeat(peers)
    errors = []
    row = dict(name=f"并行压测 · {len(nodes)} 节点 / {cfg['vus']} VU", errors=errors,
               detail=dict(nodes=nodes))
    for node, job in zip(nodes, jobs):
        node["vus"] = job["vus"]
        issues = preflight(job, node["host"]) if node["online"] else ["节点离线"]
        errors.extend(f"{node['name']} · {issue}，未施压" for issue in issues)
    if errors:
        return [row]
    with ThreadPoolExecutor(len(nodes)) as pool:
        results = pool.map(invoke, peers.values(), jobs)
        for node, result in zip(nodes, results):
            node["stats"] = result.get("detail", {})
            errors.extend(f"{node['name']} · {e}" for e in result["errors"])
            if not node["stats"].get("durations"):
                errors.append(node["name"] + " 缺少采样，取消汇总")
    if errors:
        for node in nodes:
            node["stats"].pop("durations", None)
        return [row]
    stats = aggregate(nodes)
    row["detail"].update(stats)
    if stats["p95_ms"] > limit:
        errors.append(f"合并 P95 超过 {limit} ms")
    if stats["rps"] < minimum:
        errors.append(f"各节点 RPS 之和低于 {minimum}")
    if 100 * stats["failed"] > failures:
        errors.append(f"整体失败率超过 {failures}%")
    return [row]


if __name__ == "__main__":
    from platforms.performance import load
    config = json.load(sys.stdin)
    print(json.dumps(load(dict(config, fleet=False), collect=True)[0]))
