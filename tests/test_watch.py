import json
import os
from pathlib import Path
from threading import Thread
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import unittest
from unittest.mock import patch
from time import time

from platforms.worker import dispatch


class Fixture(BaseHTTPRequestHandler):
    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.methods.append((data["method"], data["params"]))
        result = "0x1" if data["method"] == "eth_chainId" else {"number":"0xff","timestamp":hex(int(time()))}
        self.reply(dict(jsonrpc="2.0", id=1, result=result))

    def do_GET(self):
        self.reply(self.server.payload)

    def reply(self, data):
        body = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class WatchTests(unittest.TestCase):
    def setUp(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Fixture)
        self.server = server
        server.methods = []
        Thread(target=server.serve_forever, kwargs={"poll_interval":0.02},daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = f"http://127.0.0.1:{server.server_port}"
        env = patch.dict(os.environ, TF_CHAIN_RPC=url, TF_LEDGER_URL=url, TF_BOOK_URL=url)
        env.start()
        self.addCleanup(env.stop)

    def test_rpc(self):
        row = dispatch("chain", dict(target="configured", chain_id=137))[0]
        self.assertIn("链 ID 与预期不符", row["errors"])
        self.assertEqual(row["detail"]["metrics"]["最新区块"],"255")
        self.assertEqual(self.server.methods,[("eth_chainId",[]),("eth_getBlockByNumber",["latest",False])])

    def test_book(self):
        self.server.payload = dict(timestamp=int(time())-300, bids=[["2","1"],["3","1"]], asks=[["2","1"]])
        row = dispatch("book",dict(target="configured",age=30))[0]
        self.assertEqual(len(row["errors"]),3)
        self.assertIn("盘口价差超限",dispatch("book",dict(target="demo",spread=10))[0]["errors"])

    def test_ledger(self):
        suite = json.loads(Path("dashboard/templates.json").read_text())
        self.server.payload = next(t["config"] for t in suite if t["kind"]=="spot")
        self.server.payload["timestamp"] = int(time())
        self.server.payload["spot"][0]["actual"]["frozen_quote"]="1"
        row = dispatch("ledger",dict(target="configured"))[0]
        self.assertEqual(row["errors"],["第 1 笔 · frozen_quote"])
        self.assertEqual(row["detail"]["metrics"]["异常订单"],1)

    def test_missing_data(self):
        self.server.payload = {}
        row = dispatch("book", dict(target="configured"))[0]
        self.assertTrue(row["errors"])
        self.assertTrue(row["monitor"]["opened"])
        self.assertNotIn("127.0.0.1",json.dumps(row))

    def test_host_limits(self):
        from unittest.mock import Mock
        psutil = Mock()
        psutil.cpu_percent.return_value = 90
        psutil.disk_usage.return_value.percent = 91
        with patch.dict("sys.modules", psutil=psutil), patch("platforms.machine.current_memory", return_value=(90,)):
            row = dispatch("host", dict(target="local", cpu=90, ram=90, disk=90))[0]
        self.assertEqual(row["errors"], ["工作卷 占用超限"])
        self.assertEqual(row["detail"]["metrics"]["CPU（%）"], 90)

    def test_invalid_endpoint_is_redacted(self):
        with patch.dict(os.environ, TF_BOOK_URL="http://127.0.0.1:invalid/path?key=private"):
            row = dispatch("book", dict(target="configured"))[0]
        self.assertTrue(row["errors"])
        self.assertNotIn("private", json.dumps(row))
