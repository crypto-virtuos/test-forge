import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from forge import DEMO, run
from platforms.reports.render import render
from tools.reconciliation.spot import reconcile


class TestForge(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(DEMO.read_text(encoding="utf8"))
        self.order = self.data["spot"][0]

    def test_demo(self):
        rows = run(self.data)
        self.assertEqual(len(rows), 5)
        self.assertFalse(any(r["errors"] for r in rows))

    def test_missing_field_and_bool(self):
        case = self.data["api"][0]
        case["expect"] = {"missing": None, "status": True}
        self.assertEqual(len(run({"api": [case]})[0]["errors"]), 2)

    def test_status(self):
        case = self.data["api"][-1]
        case["status"] = 200
        self.assertIn("404", run({"api": [case]})[0]["errors"][0])

    def test_empty_suite(self):
        for suite in [{}, {"api": []}, {"typo": [1]}]:
            with self.assertRaises(ValueError):
                run(suite)

    def test_no_inline_credentials(self):
        with self.assertRaises(ValueError):
            run(self.data, "https://user@example.invalid")

    def test_duplicate_trade(self):
        self.order["fills"][1]["id"] = "T1"
        self.assertIn("重复", reconcile(self.order)[0])

    def test_overfill(self):
        self.order["fills"][1]["qty"] = "4"
        self.assertIn("超过", reconcile(self.order)[0])

    def test_above_limit(self):
        self.order["fills"][1]["price"] = "50201"
        self.assertIn("限价", reconcile(self.order)[0])

    def test_all_balances(self):
        for key, original in list(self.order["actual"].items()):
            with self.subTest(key=key):
                self.order["actual"][key] = "0.00000001"
                self.assertIn(key, reconcile(self.order)[0])
                self.order["actual"][key] = original

    def test_invalid_amount(self):
        for value in ["NaN", "1e9", "-1", 1.3, "0.0000000000001"]:
            self.order["qty"] = value
            with self.assertRaises(ValueError):
                reconcile(self.order)

    def test_html_escape(self):
        self.order["name"] = "<script>alert(1)</script>"
        page = render(run({"spot": [self.order]}), "OFFLINE")
        self.assertNotIn(self.order["name"], page)
        self.assertIn("&lt;script&gt;", page)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "case.json"
            self.order["actual"]["frozen_quote"] = "1"
            for data, code in [({"spot": [self.order]}, 1), ({}, 2)]:
                path.write_text(json.dumps(data), encoding="utf8")
                result = subprocess.run([sys.executable, str(DEMO.parents[2] / "forge.py"),
                                         "--out", tmp, "--suite", str(path)], capture_output=True)
                self.assertEqual(result.returncode, code)
                if code == 1:
                    report = json.loads((Path(tmp) / "results.json").read_text(encoding="utf8"))
                    self.assertIn("frozen_quote", report[0]["errors"][0])
