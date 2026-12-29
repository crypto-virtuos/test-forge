import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from platforms.performance import plan, preflight, timeline


class PerformanceTests(unittest.TestCase):
    def test_scenarios(self):
        for mode in ("step", "spike", "steady"):
            for duration in (6, 7, 20, 60):
                stages = plan(dict(mode=mode, vus=10, seconds=duration))
                self.assertEqual(sum(x["seconds"] for x in stages), duration)
                self.assertEqual(max(x["vus"] for x in stages), 10)
                self.assertEqual(stages[-1]["vus"], 1 if mode == "spike" else 10)

    def test_old_format(self):
        self.assertEqual(plan(dict(vus=2, seconds=1)), [{"vus": 2, "seconds": 1}])

    def test_guardrails(self):
        for overrides in [{"mode": "step", "seconds": 5}, {"vus": 21}, {"vus": True},
                          {"seconds": 61}, {"route": "external"}, {"mode": "other"}]:
            with self.assertRaises(ValueError):
                plan({"vus": 3, "seconds": 8, **overrides})

    def test_quotas(self):
        host = dict(cores=1.5, ram=64, memory_limit=2, free=20)
        errors = preflight(dict(min_cores=2, min_ram=4, min_free=21), host)
        self.assertEqual(len(errors), 3)
        self.assertEqual(preflight(dict(min_cores=1, min_ram=2, min_free=20), host), [])

    def test_insights(self):
        from platforms.performance import insights
        stats = dict(series=[dict(cpu=92, memory=30)] * 3, requests=100, failed=0,
                     p50_ms=2, p99_ms=15)
        self.assertEqual(len(insights(stats)), 2)
        stats["series"][1] = dict(cpu=20, memory=30)
        stats["p99_ms"] = 4
        self.assertEqual(insights(stats), [])

    def test_buckets(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "points.json"
            events = [dict(type="Point", metric="http_req_duration",
                           data=dict(time=f"2026-01-01T00:00:0{sec}.123456789Z", value=n))
                      for sec, n in [(1, 2), (1, 4), (3, 5)]]
            path.write_text("\n".join(map(json.dumps, events)))
            result = timeline(path, [{}, {}, {}])
            self.assertEqual([s["count"] for s in result], [2, 0, 1])
            self.assertEqual([s["p95"] for s in result], [4, None, 5])
