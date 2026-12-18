"""Tests for the portwait probing helpers and CLI."""

import io
import json
import unittest
from contextlib import redirect_stdout
from unittest import mock

from portwait.cli import build_parser, main
from portwait.waiter import (
    Target,
    TargetError,
    backoff_delays,
    parse_target,
    wait_for_port,
)

TARGET = Target("127.0.0.1", 6502)


class FakeClock:
    """Monotonic clock whose sleep advances the reading."""

    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class ParseTargetTest(unittest.TestCase):
    def test_host_and_port(self):
        target = parse_target("localhost:5432")
        self.assertEqual(target, Target("localhost", 5432))

    def test_ipv6_brackets(self):
        target = parse_target("[::1]:8080")
        self.assertEqual(target.host, "::1")
        self.assertEqual(target.port, 8080)

    def test_missing_port(self):
        with self.assertRaises(TargetError):
            parse_target("localhost")

    def test_port_range(self):
        with self.assertRaises(TargetError):
            parse_target("localhost:70000")


class BackoffTest(unittest.TestCase):
    def test_doubles_until_cap(self):
        schedule = backoff_delays(interval=0.5, max_interval=2.0)
        values = [next(schedule) for _ in range(5)]
        self.assertEqual(values, [0.5, 1.0, 2.0, 2.0, 2.0])

    def test_rejects_bad_bounds(self):
        with self.assertRaises(ValueError):
            next(backoff_delays(interval=0))
        with self.assertRaises(ValueError):
            next(backoff_delays(interval=2, max_interval=1))


class WaitForPortTest(unittest.TestCase):
    def test_succeeds_after_retries(self):
        clock = FakeClock()
        seen = []

        def probe_fn(target):
            seen.append(target)
            return len(seen) >= 3

        result = wait_for_port(
            TARGET,
            timeout=10,
            interval=0.5,
            max_interval=2.0,
            probe_fn=probe_fn,
            clock=clock,
            sleep=clock.sleep,
        )
        self.assertTrue(result.ok)
        self.assertEqual(result.attempts, 3)
        self.assertEqual(result.reason, "connected")

    def test_times_out(self):
        clock = FakeClock()
        result = wait_for_port(
            TARGET,
            timeout=3,
            interval=1,
            max_interval=1,
            probe_fn=lambda target: False,
            clock=clock,
            sleep=clock.sleep,
        )
        self.assertFalse(result.ok)
        self.assertEqual(result.reason, "timeout")
        self.assertAlmostEqual(result.elapsed, 3.0)


class CliTest(unittest.TestCase):
    def test_defaults(self):
        args = build_parser().parse_args(["db.local:5432"])
        self.assertEqual(args.timeout, 30.0)
        self.assertEqual(args.interval, 0.5)

    def test_bad_target_exits_usage(self):
        with self.assertRaises(SystemExit) as ctx:
            main(["db.local"])
        self.assertEqual(ctx.exception.code, 2)

    def test_success_report(self):
        buffer = io.StringIO()
        with mock.patch("portwait.cli.probe", return_value=True):
            with redirect_stdout(buffer):
                code = main(["127.0.0.1:9", "--json"])
        self.assertEqual(code, 0)
        payload = json.loads(buffer.getvalue())
        self.assertTrue(payload["ok"])

    def test_timeout_report_exit_code(self):
        buffer = io.StringIO()
        with mock.patch("portwait.cli.probe", return_value=False):
            with redirect_stdout(buffer):
                code = main(["127.0.0.1:9", "--timeout", "0.2", "--interval", "0.1"])
        self.assertEqual(code, 1)
        self.assertIn("closed", buffer.getvalue())

    def test_quiet_suppresses_output(self):
        buffer = io.StringIO()
        with mock.patch("portwait.cli.probe", return_value=True):
            with redirect_stdout(buffer):
                code = main(["127.0.0.1:9", "--quiet"])
        self.assertEqual(code, 0)
        self.assertEqual(buffer.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
