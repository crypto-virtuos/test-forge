"""移动端、行情推送、只读负载检查。"""
from contextlib import nullcontext
import json
import os
import threading

from platforms.performance import load


def app(cfg):
    platform = cfg["platform"]
    if platform not in ("Android", "iOS"):
        raise ValueError("选择 Android 或 iOS")
    raw = os.getenv("TF_" + platform.upper() + "_CAPS")
    if not raw:
        raise ValueError("未设置 TF_" + platform.upper() + "_CAPS，未执行设备测试")
    from appium import webdriver
    from appium.webdriver.common.appiumby import AppiumBy
    from appium.options.android import UiAutomator2Options
    from appium.options.ios import XCUITestOptions
    options = UiAutomator2Options() if platform == "Android" else XCUITestOptions()
    options.load_capabilities(json.loads(raw))
    driver = webdriver.Remote(os.getenv("TF_APPIUM", "http://127.0.0.1:4723"), options=options)
    try:
        driver.implicitly_wait(8)
        element = driver.find_element(AppiumBy.ACCESSIBILITY_ID, cfg["accessibility_id"])
        ok = element.is_displayed() and cfg["expected"] in element.text
        return [{"name": platform + " 元素可见性与文案", "errors": [] if ok else ["元素内容不符"]}]
    finally:
        driver.quit()


def sequence(cfg):
    from websockets.sync.client import connect
    from websockets.sync.server import serve
    demo = cfg["source"] == "demo"
    ids = cfg["sequence"]
    if not isinstance(ids, list) or not 2 <= len(ids) <= 100 or any(type(i) is not int for i in ids):
        raise ValueError("sequence 需要 2 至 100 个整数")
    if not demo and (cfg["source"] != "configured" or not os.getenv("TF_WS_URL")):
        raise ValueError("配置 TF_WS_URL 后选择 configured")

    def publish(ws):
        for i in ids:
            ws.send(json.dumps({"seq": i}))

    with serve(publish, "127.0.0.1", 0) if demo else nullcontext() as server:
        if demo:
            threading.Thread(target=server.serve_forever, daemon=True).start()
        address = f"ws://127.0.0.1:{server.socket.getsockname()[1]}" if demo else os.environ["TF_WS_URL"]
        try:
            with connect(address, open_timeout=6, close_timeout=2) as ws:
                seq = [json.loads(ws.recv(timeout=3))["seq"] for _ in ids]
        finally:
            if demo:
                server.shutdown()
    errors = [f"序列不连续 {a} → {b}" for a, b in zip(seq, seq[1:]) if b != a + 1]
    return [{"name": "WebSocket 推送连续性", "detail": seq, "errors": errors}]
