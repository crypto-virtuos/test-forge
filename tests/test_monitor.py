import unittest
from unittest.mock import Mock, patch

from platforms.monitor import incident, monitor, request_check, field_at


class MonitorTests(unittest.TestCase):
    def test_preview_recovery_and_reset(self):
        cfg = dict(target="demo", failures=2, simulate=True)
        def step(previous, **overrides):
            return monitor("httpcheck", {**cfg, **overrides, "_monitor": {"previous":previous}})[0]
        first = step({})
        self.assertFalse(first["monitor"]["opened"])
        second = step(first["monitor"])
        self.assertTrue(second["monitor"]["opened"])
        self.assertIn("抑制", step(second["monitor"])["detail"]["notice"])
        self.assertIn("恢复", step(second["monitor"], simulate=False)["detail"]["notice"])
        self.assertEqual(step(second["monitor"], route="balance")["monitor"]["streak"], 1)

    def test_delivery_failure_retries(self):
        send = Mock(side_effect=[False, True, False, True])
        state = {}
        for failed, opened in [(True, False), (True, True), (True, True),
                               (False, True), (False, False), (False, False)]:
            state, _ = incident(failed, state, 1, send)
            self.assertEqual(state["opened"], opened)
        self.assertEqual(send.call_count, 4)

    @patch("platforms.monitor.post")
    def test_retry_never_sends(self, post):
        row = monitor("httpcheck", dict(target="demo", simulate=True, notify=True,
                      _monitor={"retry": True}))[0]
        self.assertNotIn("monitor", row)
        post.assert_not_called()

    def test_fields(self):
        self.assertEqual(field_at({"items":[{"value":22}]}, "items.0.value"), 22)
        row = monitor("httpcheck", dict(target="demo", status=201, rules='{"unknown":0}'))[0]
        self.assertEqual(len(row["errors"]), 2)

    def test_timeout(self):
        with patch("platforms.monitor.build_opener") as opener:
            opener.return_value.open.side_effect = TimeoutError()
            self.assertIn("超时", request_check("http://localhost", 200, {}, {})[0])

    def test_limits(self):
        for cfg in [dict(failures=0),dict(budget=-1),dict(status=True),dict(rules="[]")]:
            with self.assertRaises(ValueError):
                monitor("httpcheck", dict(target="demo", **cfg))
