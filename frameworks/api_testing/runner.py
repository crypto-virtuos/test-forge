"""GET JSON 合约校验，禁止跟随重定向，报告只输出失败字段。"""
import http.client
import json
from urllib.parse import urlsplit


def check_api(base, case, timeout=5):
    url = urlsplit(base)
    if url.scheme not in ("http", "https") or not url.hostname or url.username is not None:
        raise ValueError("需要 HTTP(S) 基础地址，禁止内嵌凭据")
    if url.query or url.fragment or not case["path"].startswith("/") or case["path"].startswith("//"):
        raise ValueError("检查基础地址及请求路径")
    connection = http.client.HTTPSConnection if url.scheme == "https" else http.client.HTTPConnection
    client = connection(url.hostname, url.port, timeout=timeout)
    try:
        client.request("GET", url.path.rstrip("/") + case["path"], headers={"Accept": "application/json"})
        response = client.getresponse()
        if response.status != case["status"]:
            return [f"HTTP 预期 {case['status']}，实际 {response.status}"]
        body = response.read(1048577)
        if len(body) > 1048576:
            return ["响应超过 1 MiB"]
        data = json.loads(body)
        if not isinstance(data, dict):
            return ["响应不是 JSON 对象"]
        return [f"字段 {key} 缺失或值不符" for key, value in case["expect"].items()
                if key not in data or type(data[key]) is not type(value) or data[key] != value]
    except (OSError, http.client.HTTPException, ValueError) as exc:
        return [f"请求或解析失败：{type(exc).__name__}"]
    finally:
        client.close()
