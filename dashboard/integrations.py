"""独立集成验收，所有 HTTP、WebSocket、设备协议与图片留在本机。"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from platforms.worker import dispatch
from platforms.probes import browser_page, navigate

TEMPLATES = json.loads(Path("dashboard/templates.json").read_text(encoding="utf8"))


def run(kind, **overrides):
    template = next(t["config"] for t in TEMPLATES if t["kind"] == kind)
    return dispatch(kind, {**template, **overrides})[0]


class LocalBridge(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, value):
        body = json.dumps(value).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        value = "行情" if self.path.endswith("/text") else True
        self.reply({"value": value})

    def do_DELETE(self):
        self.server.released = True
        self.reply({"value": None})

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.calls.append((self.path, data))
        if self.path == "/llm":
            good = run("review")["detail"]["cases"]
            cases = good if len(self.server.calls) == 2 else [{"title": "缺少边界"}]
            self.reply({"choices": [{"message": {"content": json.dumps({"cases": cases})}}]})
        elif self.path == "/session":
            self.reply({"value": {"sessionId": "local", "capabilities": {"platformName": "Android"}}})
        elif self.path.endswith("/element"):
            self.reply({"value": {"element-6066-11e4-a52e-4f735466cecf": "demo"}})
        elif self.path == "/lark":
            self.reply({"code": 0})
        else:
            self.reply({"value": True})


class Integrations(unittest.TestCase):
    def setUp(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), LocalBridge)
        self.server = server
        server.calls = []
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.base = f"http://127.0.0.1:{server.server_port}"

    def test_app_protocol(self):
        with patch.dict(os.environ, TF_APPIUM=self.base, TF_ANDROID_CAPS="{}", TF_IOS_CAPS="{}"):
            for platform in ["Android", "iOS"]:
                self.server.released = False
                self.assertFalse(run("app", platform=platform)["errors"])
                self.assertTrue(self.server.released)
            platforms = [d["capabilities"]["alwaysMatch"]["platformName"].lower()
                         for path, d in self.server.calls if path == "/session"]
            self.assertEqual(platforms, ["android", "ios"])

    def test_review(self):
        with patch.dict(os.environ, TF_LLM_URL=self.base + "/llm", TF_LLM_MODEL="local", TF_LLM_KEY=""):
            row = run("review", mode="llm")
            self.assertEqual(len(row["detail"]["reviews"]), 2)
            self.assertFalse(row["errors"])

    def test_alert(self):
        with patch.dict(os.environ, TF_LARK_WEBHOOK=self.base + "/lark"):
            self.assertFalse(run("inspect", notify=True)["errors"])
            self.assertFalse(self.server.calls)
            self.assertTrue(run("inspect", notify=True, expected="absent")["errors"])
            self.assertEqual(self.server.calls[0][0], "/lark")
            self.assertIn("关键区域", self.server.calls[0][1]["content"]["text"])

    def test_stream(self):
        self.assertFalse(run("ws")["errors"])
        self.assertTrue(run("ws", sequence=[100, 102])["errors"])

    def test_design(self):
        self.assertTrue(run("visual", shift=40)["errors"])
        with TemporaryDirectory() as tmp:
            baseline = Path(tmp) / "reference.png"
            target = Path(tmp) / "page.html"
            with browser_page() as p:
                navigate(p, "demo")
                p.screenshot(path=str(baseline))
                target.write_text(p.content())
            with patch.dict(os.environ, TF_DESIGN_PNG=str(baseline), TF_PAGE_URL=target.as_uri()):
                self.assertFalse(run("visual", baseline="mcp")["errors"])

    @patch.dict(os.environ, TF_LOAD_HOSTS="")
    def test_parallel(self):
        result = run("load", fleet=True, vus=5, seconds=2, p95_ms=5000)
        self.assertFalse(result["errors"])
        detail = result["detail"]
        nodes = detail["nodes"]
        self.assertEqual([n["vus"] for n in nodes], [3, 2])
        self.assertEqual(detail["requests"], sum(n["stats"]["requests"] for n in nodes))
        self.assertNotIn("durations", json.dumps(detail))

    def test_load(self):
        result = run("load", seconds=2, p95_ms=1000)
        self.assertFalse(result["errors"])
        data = result["detail"]
        self.assertEqual(data["requests"], sum(s["count"] for s in data["series"]))
        self.assertGreater(data["machine"]["logical"], 0)
        with patch("platforms.performance.measure") as measure:
            self.assertTrue(run("load", min_cores=99999)["errors"])
            measure.assert_not_called()
        slow = run("load", min_rps=10000, seconds=1)
        self.assertIn("吞吐量", slow["errors"][0])


if __name__ == "__main__":
    unittest.main()
