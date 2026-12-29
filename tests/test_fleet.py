import os
import unittest
from unittest.mock import patch

from platforms.fleet import aggregate, distribute, registry, split


class FleetTests(unittest.TestCase):
    def test_aliases(self):
        for value in ["a a", "a -v", "a bad;cmd", "a", "a b c d e"]:
            with patch.dict(os.environ, TF_LOAD_HOSTS=value), self.assertRaises(ValueError):
                registry()

    def test_plan(self):
        cfg = dict(vus=11, seconds=9, mode="step", extra="not for agents")
        jobs = split(cfg, 4)
        self.assertEqual([j["vus"] for j in jobs], [3, 3, 3, 2])
        self.assertNotIn("extra", jobs[0])
        with self.assertRaises(ValueError):
            split(dict(cfg, vus=7), 4)

    def test_weighted(self):
        rows = [dict(stats=dict(requests=99, failed=0, rps=10, durations=[2]*99)),
                dict(stats=dict(requests=1, failed=1, rps=1, durations=[100]))]
        totals = aggregate(rows)
        self.assertEqual(totals["p95_ms"], 2)
        self.assertEqual(totals["failed"], 0.01)
        self.assertEqual(totals["rps"], 11)

    @patch.dict(os.environ, TF_LOAD_HOSTS="")
    @patch("platforms.fleet.invoke")
    def test_reject_before_launch(self, invoke):
        invoke.side_effect = [dict(errors=["offline"]), dict(cores=1, ram=1, memory_limit=None, free=3)]
        result = distribute(dict(vus=5, seconds=7, min_ram=4))[0]
        self.assertEqual(len(result["errors"]), 2)
        self.assertEqual(invoke.call_count, 2)
