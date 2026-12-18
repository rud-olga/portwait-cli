# portwait-cli

`portwait` blocks until a TCP endpoint starts accepting connections, which is
handy in shell scripts that start a service and then need to talk to it. The
waiting policy is capped exponential backoff rather than a fixed sleep loop,
so a slow start does not burn a thousand connect attempts.

## Behaviour

- target syntax is `host:port`; bracketed IPv6 literals such as `[::1]:5432` work
- the first attempt happens immediately, then delays double from `--interval`
  up to `--max-interval`
- the total wall clock budget is `--timeout`, measured with a monotonic clock
- each connect attempt has its own socket timeout (`--connect-timeout`)
- exit code 0 means the port opened, 1 means the budget ran out, 2 means the
  command line was rejected
- `--json` prints a single report object; `--quiet` prints nothing

## Usage

    python -m portwait db.local:5432 --timeout 30 --interval 0.5

    {"attempts": 4, "elapsed": 1.75, "ok": true, "reason": "connected", "target": "db.local:5432"}

Typical use inside a script:

    python -m portwait "$HOST:$PORT" --timeout 20 || exit 1

## Caveats

- only a plain TCP handshake is checked, no protocol greeting is exchanged
- DNS is resolved on every attempt, so a flapping resolver slows the loop
- the backoff schedule is deterministic; no jitter is added
- a port that opens and closes again between attempts is still reported as open

## Tests

    python -m unittest discover -s tests -v
