"""Command line front end for portwait."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Optional, Sequence

from portwait.waiter import (
    DEFAULT_INTERVAL,
    DEFAULT_MAX_INTERVAL,
    DEFAULT_TIMEOUT,
    TargetError,
    WaitResult,
    parse_target,
    probe,
    wait_for_port,
)

EXIT_OK = 0
EXIT_TIMEOUT = 1
EXIT_USAGE = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="portwait",
        description="Wait until a TCP port accepts connections.",
    )
    parser.add_argument("target", help="host:port to poll")
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        help="total wait budget in seconds (default: 30)",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=DEFAULT_INTERVAL,
        help="initial delay between attempts (default: 0.5)",
    )
    parser.add_argument(
        "--max-interval",
        type=float,
        default=DEFAULT_MAX_INTERVAL,
        help="upper bound for the backoff delay (default: 5)",
    )
    parser.add_argument(
        "--connect-timeout",
        type=float,
        default=1.0,
        help="per-attempt socket timeout (default: 1)",
    )
    parser.add_argument("--json", action="store_true", help="emit a JSON report")
    parser.add_argument("--quiet", action="store_true", help="suppress stdout")
    return parser


def _print_result(result: WaitResult, as_json: bool, quiet: bool) -> None:
    if quiet:
        return
    if as_json:
        print(json.dumps(result.as_dict(), sort_keys=True))
        return
    status = "open" if result.ok else "closed"
    print(
        f"{result.target} {status} after {result.attempts} attempts "
        f"in {result.elapsed:.2f}s"
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        target = parse_target(args.target)
    except TargetError as exc:
        parser.error(str(exc))
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    if args.interval <= 0:
        parser.error("--interval must be positive")
    if args.max_interval < args.interval:
        parser.error("--max-interval must be >= --interval")

    def attempt(candidate):
        return probe(candidate, connect_timeout=args.connect_timeout)

    result = wait_for_port(
        target,
        timeout=args.timeout,
        interval=args.interval,
        max_interval=args.max_interval,
        probe_fn=attempt,
    )
    _print_result(result, args.json, args.quiet)
    return EXIT_OK if result.ok else EXIT_TIMEOUT


if __name__ == "__main__":
    sys.exit(main())
