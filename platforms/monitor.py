"""只读巡检；外部地址只由服务端设置。"""
from contextlib import nullcontext
from http.client import HTTPException
import hashlib
import json
import os
from time import perf_counter
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler

from platforms.mock_server.server import mock_server
from platforms.review import post


class DirectOnly(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def integer(cfg, key, default, low, high):
    value = cfg.get(key, default)
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{key} 需要 {low}–{high} 的整数")
    return value


def field_at(data, path):
    for part in path.split("."):
        if isinstance(data, list) and part.isascii() and part.isdecimal():
            data = data[int(part)]
        else:
            data = data[part]
    return data


def request_check(url, status, rules, detail):
    errors = []
    start = perf_counter()
    try:
        try:
            response = build_opener(DirectOnly()).open(url, timeout=5)
        except HTTPError as exc:
            response = exc
        with response:
            detail["status"] = response.status
            if response.status != status:
                errors.append(f"HTTP 预期 {status}，实际 {response.status}")
            body = response.read(524289)
        if len(body) > 524288:
            return errors + ["响应超过 512 KiB"]
        if rules:
            payload = json.loads(body)
            for path, value in rules.items():
                try:
                    actual = field_at(payload, path)
                    if type(actual) != type(value) or actual != value:
                        errors.append(f"业务字段 {path} 类型或值不符")
                except (KeyError, TypeError, IndexError):
                    errors.append(f"缺少业务字段 {path}")
    except (ValueError, RecursionError):
        errors.append("响应不是有效 JSON")
    except (OSError, HTTPException):
        errors.append("连接异常或读取超时")
    finally:
        detail["elapsed"] = round((perf_counter() - start) * 1000, 2)
    return errors


def inspect_api(cfg):
    status = integer(cfg, "status", 200, 100, 599)
    try:
        rules = json.loads(cfg.get("rules", "{}"))
    except (TypeError, ValueError):
        raise ValueError("字段断言需填写 JSON 对象") from None
    if not isinstance(rules, dict) or len(rules) > 20 or any(
            not k or len(k) > 80 or isinstance(v, (list, dict)) for k, v in rules.items()):
        raise ValueError("最多 20 个字段，使用点路径和简单值")
    paths = {"health": "/health", "order": "/orders/O-101", "balance": "/balances/USDT"}
    demo = cfg.get("target") == "demo"
    if demo:
        path = paths[cfg.get("route", "health")]
    else:
        path = os.getenv("TF_INSPECT_URL", "")
        parts = urlsplit(path)
        if cfg.get("target") != "configured" or parts.scheme not in ("http", "https") or not parts.hostname or parts.username:
            raise ValueError("请在服务端配置 TF_INSPECT_URL 为授权的 HTTP(S) 地址")
    detail = {"checks": len(rules), "expectedStatus": status}
    with mock_server() if demo else nullcontext("") as base:
        errors = request_check(base + path, status, rules, detail)
    return {"name": "接口状态与业务字段", "errors": errors, "detail": detail}


def incident(failed, previous, limit, send):
    streak = previous.get("streak", 0) + 1 if failed else 0
    opened = previous.get("opened", False)
    state = {"streak": streak, "opened": opened}
    if failed and opened:
        return state, "持续异常 · 已抑制重复通知"
    if failed and streak < limit:
        return state, f"告警观察中 · {streak}/{limit}"
    if not failed and not opened:
        return state, "无告警"
    event = "巡检异常" if failed else "巡检恢复"
    if send is not None and not send(event):
        return state, f"{event} · Lark 发送失败，请检查配置"
    state["opened"] = failed
    return state, event + (" · 已发送 Lark 通知" if send else " · 告警预览")


def monitor(kind, cfg):
    from platforms.probes import page_check
    from platforms.watch import ENDPOINTS, PROBES, check
    threshold = integer(cfg, "failures", 1, 1, 20)
    budget = integer(cfg, "budget", 0, 0, 60000)
    context = cfg.get("_monitor", {})
    rule = {k: v for k, v in cfg.items() if k not in ("simulate", "screenshot", "_monitor")}
    endpoint = "TF_INSPECT_URL" if kind == "httpcheck" else "TF_PAGE_URL"
    endpoint = ENDPOINTS.get(kind, endpoint)
    identity = [kind, rule, os.getenv(endpoint) if cfg.get("target") == "configured" else None]
    signature = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    previous = context.get("previous") or {}
    if previous.get("signature") != signature:
        previous = {}
    if kind in PROBES:
        row = check(kind, cfg)
    else:
        row = inspect_api(cfg) if kind == "httpcheck" else page_check(cfg)
    errors, detail = row["errors"], row["detail"]
    if budget and detail["elapsed"] > budget:
        errors.append(f"巡检耗时超过 {budget} ms")
    if cfg.get("simulate") is True and cfg.get("target") == "demo":
        errors.append("本地故障演练")
    detail["budget"] = budget
    detail["threshold"] = threshold

    def notify(event):
        text = f"TestForge {event} · 任务 #{context.get('task', '-')} · 执行 #{context.get('run', '-')}"
        if errors:
            text += " · " + " / ".join(errors[:3])
        try:
            result = post(os.environ["TF_LARK_WEBHOOK"], {"msg_type": "text", "content": {"text": text}})
            return result.get("code", result.get("StatusCode")) == 0
        except Exception:
            return False

    if context.get("retry"):
        detail["notice"] = "快照复测 · 不通知，不影响告警状态"
    else:
        send = notify if cfg.get("notify") is True else None
        state, detail["notice"] = incident(bool(errors), previous, threshold, send)
        row["monitor"] = dict(state, signature=signature)
    return [row]
