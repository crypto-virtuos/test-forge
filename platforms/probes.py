"""页面巡检、Lark 告警和基准图差异检测。"""
import asyncio
import base64
import os
import shutil
import sys
from contextlib import contextmanager
from pathlib import Path

from platforms.review import post

HTML = """<style>body{background:#101929;color:white;padding:50px;font:24px sans-serif}
button{border:0;color:#102022;background:#60e2bc;padding:16px 90px;font-size:20px}</style>
<div id="order">BTC/USDT</div><h1>50,200.00</h1><button>Buy BTC</button>"""


@contextmanager
def browser_page():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        path = os.getenv("TF_CHROME") or shutil.which("chromium")
        if not path and Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome").exists():
            path = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
        browser = pw.chromium.launch(executable_path=path)
        try:
            page = browser.new_page(viewport={"width": 960, "height": 540})
            page.set_default_timeout(5000)
            yield page
        finally:
            browser.close()


def navigate(page, target):
    if target == "demo":
        page.set_content(HTML)
    elif target == "configured" and os.getenv("TF_PAGE_URL"):
        page.goto(os.environ["TF_PAGE_URL"], wait_until="load", timeout=15000)
    else:
        raise ValueError("目标需设为 demo，或配置 TF_PAGE_URL 后选择 configured")


def inspect_page(cfg):
    errors = []
    with browser_page() as page:
        page.on("pageerror", lambda _: errors.append("页面脚本异常"))
        page.on("response", lambda r: errors.append(f"{r.request.resource_type} 返回 HTTP {r.status}")
                if r.status >= 400 else None)
        page.on("requestfailed", lambda r: errors.append(r.resource_type + " 请求失败"))
        try:
            navigate(page, cfg["target"])
            node = page.locator(cfg["selector"]).first
            node.wait_for(state="visible")
            if cfg["expected"] not in node.inner_text():
                errors.append("关键区域文案不符")
            if node.evaluate("e=>e.getBoundingClientRect().right>innerWidth || e.scrollWidth>e.clientWidth"):
                errors.append("关键区域水平溢出")
        except ValueError:
            raise
        except Exception:
            errors.append("页面加载失败或关键元素不可见")
    errors = list(dict.fromkeys(errors))
    detail = "无告警"
    if errors:
        detail = "告警预览 · " + " / ".join(errors)
        if cfg.get("notify") is True:
            hook = os.getenv("TF_LARK_WEBHOOK")
            if not hook:
                errors.append("未配置 TF_LARK_WEBHOOK")
            else:
                try:
                    result = post(hook, {"msg_type": "text", "content": {"text": "TestForge 巡检异常 " + detail}})
                    if result.get("code", result.get("StatusCode")) != 0:
                        raise RuntimeError()
                    detail = "已发送 Lark 通知"
                except Exception:
                    errors.append("Lark 发送失败")
    return [{"name": "页面、请求与布局巡检", "errors": errors, "detail": detail}]


async def reference():
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    params = StdioServerParameters(command=sys.executable, args=["-m", "platforms.design_mcp"],
                                   env={"TF_DESIGN_PNG": os.environ["TF_DESIGN_PNG"]})
    async with stdio_client(params) as streams:
        async with ClientSession(*streams) as session:
            await session.initialize()
            result = await session.call_tool("design_reference", {})
            if result.isError:
                raise ValueError("无法获取设计稿")
            return base64.b64decode(result.content[0].data)


def visual(cfg):
    import cv2
    import numpy as np
    threshold = float(cfg["max_ratio"])
    if not 0 <= threshold <= 1:
        raise ValueError("max_ratio 应在 0 到 1 之间")
    demo = cfg["baseline"] == "demo"
    if not demo and (cfg["baseline"] != "mcp" or not os.getenv("TF_DESIGN_PNG")):
        raise ValueError("MCP 模式需要 TF_DESIGN_PNG 和 TF_PAGE_URL")
    baseline = None if demo else asyncio.run(reference())
    with browser_page() as page:
        navigate(page, "demo" if demo else "configured")
        if demo:
            baseline = page.screenshot()
            page.locator("button").evaluate("(e,x)=>e.style.transform='translateX('+x+'px)'", int(cfg["shift"]))
        current = page.screenshot(animations="disabled")
    a, b = [cv2.imdecode(np.frombuffer(image, np.uint8), cv2.IMREAD_COLOR) for image in (baseline, current)]
    if a is None or a.shape != b.shape:
        raise ValueError("请使用与页面相同尺寸的 960 × 540 PNG")
    mask = cv2.absdiff(a, b).max(axis=2) > 24
    ratio = float(mask.mean())
    b[mask] = (72, 64, 244)
    thumb = cv2.imencode(".jpg", b, [cv2.IMWRITE_JPEG_QUALITY, 80])[1]
    return [{"name": f"像素差异 {ratio:.3%} · 阈值 {threshold:.3%}",
             "errors": ["差异超限，红色标记为变化区域"] if ratio > threshold else [],
             "image": base64.b64encode(thumb).decode()}]
