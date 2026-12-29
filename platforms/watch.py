"""专项巡检。外部只读取服务端预设的授权快照和固定 RPC 方法。"""
from decimal import Decimal, localcontext
from http.client import HTTPException
import json
import os
import re
from time import perf_counter, time
from urllib.parse import urlsplit
from urllib.request import Request, build_opener

from tools.reconciliation.spot import amount, reconcile
from platforms.monitor import DirectOnly, integer

ENDPOINTS = {"chain": "TF_CHAIN_RPC", "book": "TF_BOOK_URL", "ledger": "TF_LEDGER_URL"}


def fetch(kind, payload=None):
    url = os.getenv(ENDPOINTS[kind], "")
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username:
        raise ValueError("请在服务端设置 " + ENDPOINTS[kind])
    body = json.dumps(payload).encode() if payload else None
    req = Request(url, data=body, headers={"Content-Type": "application/json"} if body else {})
    try:
        with build_opener(DirectOnly()).open(req, timeout=5) as response:
            data = response.read(524289)
    except ValueError:
        raise ValueError("请检查服务端数据源地址") from None
    if len(data) > 524288:
        raise ValueError("响应超过 512 KiB")
    return json.loads(data)


def rpc(method, params):
    payload = dict(jsonrpc="2.0", method=method, params=params, id=1)
    response = fetch("chain", payload)
    if (not isinstance(response, dict) or response.get("jsonrpc") != "2.0"
            or response.get("id") != 1 or "error" in response or response.get("result") is None):
        raise ValueError(method + " 未返回有效结果")
    return response["result"]


def quantity(value):
    if not isinstance(value, str) or not re.fullmatch(r"0x[0-9a-fA-F]{1,64}", value):
        raise ValueError("RPC 数量需为十六进制字符串")
    return int(value, 16)


def freshness(stamp, cfg, metrics, errors):
    if type(stamp) is not int or stamp < 0:
        raise ValueError("时间戳需为 Unix 秒整数")
    age = int(time()) - stamp
    metrics["数据年龄（秒）"] = age
    if age < -5:
        errors.append("时间戳超前，请检查单位和时钟")
    if age > integer(cfg, "age", 60, 1, 86400):
        errors.append("数据已过期")


def chain(cfg, demo, metrics, errors):
    expected = integer(cfg, "chain_id", 1, 1, 2**53 - 1)
    if demo:
        network = 1
        block = dict(number="0x100", timestamp=hex(int(time()) - 3))
    else:
        network = quantity(rpc("eth_chainId", []))
        block = rpc("eth_getBlockByNumber", ["latest", False])
    metrics.update({"链 ID": str(network), "最新区块": str(quantity(block["number"]))})
    if network != expected:
        errors.append("链 ID 与预期不符")
    freshness(quantity(block["timestamp"]), cfg, metrics, errors)


def side_prices(levels, side):
    if not isinstance(levels, list) or not 1 <= len(levels) <= 500:
        raise ValueError(side + "档位为空或超过 500 档")
    prices = []
    for level in levels:
        if not isinstance(level, list) or len(level) != 2:
            raise ValueError("盘口档位需要价格与数量")
        price, size = map(amount, level)
        if not price or not size:
            raise ValueError("价格和数量必须大于零")
        prices.append(price)
    return prices


def book(cfg, demo, metrics, errors):
    data = (dict(timestamp=int(time()), bids=[["100","2"],["99","1"]],
                 asks=[["100.2","3"],["101","2"]]) if demo else fetch("book"))
    freshness(data["timestamp"], cfg, metrics, errors)
    bids = side_prices(data["bids"], "买盘")
    asks = side_prices(data["asks"], "卖盘")
    if bids != sorted(set(bids), reverse=True) or asks != sorted(set(asks)):
        errors.append("档位未严格排序或价格重复")
    bid, ask = max(bids), min(asks)
    threshold = integer(cfg, "spread", 50, 0, 10000)
    with localcontext() as ctx:
        ctx.prec = 80
        delta = (ask - bid) * 20000
        metrics.update({"买一": str(bid), "卖一": str(ask), "价差（bp）": f"{delta/(ask+bid):.4f}"})
        if ask <= bid:
            errors.append("买卖价倒挂或锁盘")
        elif delta > Decimal(threshold) * (ask + bid):
            errors.append("盘口价差超限")


def ledger(cfg, demo, metrics, errors):
    if demo:
        with open("dashboard/templates.json", encoding="utf8") as source:
            suite = next(t["config"] for t in json.load(source) if t["kind"] == "spot")
        data = dict(timestamp=int(time()), spot=suite["spot"])
    else:
        data = fetch("ledger")
    freshness(data["timestamp"], cfg, metrics, errors)
    orders = data["spot"]
    if not isinstance(orders, list) or not 1 <= len(orders) <= 100:
        raise ValueError("需要 1–100 笔已结束限价买单")
    bad = 0
    for i, order in enumerate(orders, 1):
        problems = reconcile(order)
        if problems:
            bad += 1
            if bad <= 10:
                # 消息可能外发，只带序号和错误项。
                errors.append(f"第 {i} 笔 · " + problems[0].split(" 预期")[0])
    metrics.update({"订单总数": len(orders), "异常订单": bad})


def host(cfg, demo, metrics, errors):
    import psutil
    from platforms.machine import current_memory
    readings = [("cpu", "CPU", psutil.cpu_percent(interval=0.5)),
                ("ram", "内存", current_memory()[0]),
                ("disk", "工作卷", psutil.disk_usage(".").percent)]
    for key, label, measured in readings:
        metrics[label + "（%）"] = measured
        if measured > integer(cfg, key, 90, 0, 100):
            errors.append(label + " 占用超限")


PROBES = {"chain": ("EVM 节点", chain), "ledger": ("现货终态对账", ledger),
          "book": ("行情盘口", book), "host": ("执行机资源", host)}


def check(kind, cfg):
    title, probe = PROBES[kind]
    errors, metrics = [], {}
    started = perf_counter()
    try:
        if kind != "host" and cfg.get("target") not in ("demo", "configured"):
            raise ValueError("请指定本地演示或已配置环境")
        probe(cfg, cfg.get("target") == "demo", metrics, errors)
    except (OSError, HTTPException):
        errors.append("数据源不可用，请检查连接、HTTP 状态与超时")
    except (KeyError, TypeError, RecursionError, json.JSONDecodeError, UnicodeError):
        errors.append("响应结构不符，请核对采集协议")
    except ValueError as exc:
        errors.append(str(exc)[:120])
    detail = dict(title=title, metrics=metrics, elapsed=round(1000*(perf_counter()-started),2))
    return dict(name=title, errors=errors, detail=detail)
