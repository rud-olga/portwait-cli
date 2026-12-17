"""TCP port probing with capped exponential backoff.

The waiting policy is kept separate from the socket call so the schedule can
be exercised in tests without opening real connections.
"""

from __future__ import annotations

import socket
import time
from dataclasses import dataclass
from typing import Callable, Iterator

DEFAULT_TIMEOUT = 30.0
DEFAULT_INTERVAL = 0.5
DEFAULT_MAX_INTERVAL = 5.0
DEFAULT_FACTOR = 2.0


class TargetError(ValueError):
    """Raised when a ``host:port`` string cannot be interpreted."""


@dataclass(frozen=True)
class Target:
    """A host and port pair."""

    host: str
    port: int

    def __str__(self) -> str:
        return f"{self.host}:{self.port}"


@dataclass
class WaitResult:
    """Outcome of a single :func:`wait_for_port` call."""

    target: Target
    ok: bool
    attempts: int
    elapsed: float
    reason: str = ""

    def as_dict(self) -> dict:
        return {
            "target": str(self.target),
            "ok": self.ok,
            "attempts": self.attempts,
            "elapsed": round(self.elapsed, 3),
            "reason": self.reason,
        }


def parse_target(raw: str) -> Target:
    """Parse ``host:port`` into a :class:`Target`.

    IPv6 literals are accepted in bracket form, for example ``[::1]:5432``.
    """
    text = raw.strip()
    if not text:
        raise TargetError("empty target")
    if text.startswith("["):
        host, sep, rest = text[1:].partition("]")
        if not sep or not rest.startswith(":"):
            raise TargetError(f"malformed IPv6 target: {raw!r}")
        port_text = rest[1:]
    else:
        host, sep, port_text = text.rpartition(":")
        if not sep:
            raise TargetError(f"missing port in target: {raw!r}")
    if not host:
        raise TargetError("missing host")
    try:
        port = int(port_text, 10)
    except ValueError as exc:
        raise TargetError(f"port is not a number: {port_text!r}") from exc
    if not 1 <= port <= 65535:
        raise TargetError(f"port out of range: {port}")
    return Target(host=host, port=port)


def probe(target: Target, connect_timeout: float = 1.0) -> bool:
    """Return ``True`` when a TCP connection to *target* succeeds."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(connect_timeout)
        try:
            sock.connect((target.host, target.port))
        except OSError:
            return False
    return True


def backoff_delays(
    interval: float = DEFAULT_INTERVAL,
    max_interval: float = DEFAULT_MAX_INTERVAL,
    factor: float = DEFAULT_FACTOR,
) -> Iterator[float]:
    """Yield sleep durations, growing from *interval* up to *max_interval*."""
    if interval <= 0:
        raise ValueError("interval must be positive")
    if max_interval < interval:
        raise ValueError("max_interval must not be smaller than interval")
    delay = interval
    while True:
        yield delay
        delay = min(delay * factor, max_interval)


def wait_for_port(
    target: Target,
    timeout: float = DEFAULT_TIMEOUT,
    interval: float = DEFAULT_INTERVAL,
    max_interval: float = DEFAULT_MAX_INTERVAL,
    probe_fn: Callable[[Target], bool] = probe,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> WaitResult:
    """Poll *target* until it accepts a connection or the budget runs out."""
    if timeout <= 0:
        raise ValueError("timeout must be positive")
    started = clock()
    deadline = started + timeout
    schedule = backoff_delays(interval, max_interval)
    attempts = 0
    while True:
        attempts += 1
        if probe_fn(target):
            return WaitResult(target, True, attempts, clock() - started, "connected")
        remaining = deadline - clock()
        if remaining <= 0:
            return WaitResult(target, False, attempts, clock() - started, "timeout")
        delay = next(schedule)
        sleep(min(delay, remaining))
