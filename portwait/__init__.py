"""portwait: wait for a TCP endpoint to accept connections.

The package exposes the probing primitives in :mod:`portwait.waiter` and a
small command line front end in :mod:`portwait.cli`.
"""

from portwait.waiter import (
    Target,
    TargetError,
    WaitResult,
    backoff_delays,
    parse_target,
    probe,
    wait_for_port,
)

__all__ = [
    "Target",
    "TargetError",
    "WaitResult",
    "backoff_delays",
    "parse_target",
    "probe",
    "wait_for_port",
]

__version__ = "0.1.0"
