import json
import unittest
from pathlib import Path
from unittest.mock import patch

from platforms.worker import dispatch
from platforms.review import assess


class PlatformTests(unittest.TestCase):
    def setUp(self):
        self.templates = json.loads(Path("dashboard/templates.json").read_text(encoding="utf8"))
        self.review = next(t["config"] for t in self.templates if t["kind"] == "review")

    def test_samples(self):
        for t in self.templates:
            if t["kind"] in ("api", "spot", "review"):
                rows = dispatch(t["kind"], t["config"])
                self.assertEqual(any(r["errors"] for r in rows), "故障演示" in t["name"])

    def test_reject(self):
        rows = assess(dict(self.review, mode="manual", cases=[{"tag": "正常", "title": "粗略用例"}]))
        self.assertIn("未达标退回", rows[0]["errors"][0])

    @patch("platforms.review.generate")
    def test_agent_revision(self, generate):
        good = assess(self.review)[0]["detail"]["cases"]
        generate.side_effect = [[{"title": "无步骤"}], good]
        row = assess(dict(self.review, mode="llm"))[0]
        self.assertFalse(row["errors"])
        self.assertEqual(len(row["detail"]["reviews"]), 2)
        self.assertTrue(generate.call_args.args[1])

    def test_no_unconfigured_device(self):
        with patch.dict("os.environ", {}, clear=True):
            for platform in ("Android", "iOS"):
                with self.assertRaisesRegex(ValueError, "未执行"):
                    dispatch("app", {"platform": platform})

    def test_forbid_unknown_suite(self):
        with self.assertRaises(ValueError):
            dispatch("api", {"spot": []})
