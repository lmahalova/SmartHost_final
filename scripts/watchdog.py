"""Watchdog: tells the team on Telegram when the SmartHost backend is down (FR-09).

A crashed or unreachable server cannot send its own alert, so this runs as a separate process (on a
deployment, ideally on a different machine or service). Every --interval seconds it calls
GET /api/v1/health. When --failures checks in a row fail (3 by default), it sends:

    [ALERT] SmartHost backend is down since HH:MM (N failed health checks in a row; threshold: 3)

where HH:MM is the time of the first failed check (this machine's local time). When the backend is
healthy again, it sends one message:

    [RECOVERED] SmartHost backend is back up (down since HH:MM, N min)

A check fails when the API does not answer within --timeout seconds, answers with an error status
(503 = the database check failed), or answers something that is not a healthy health report.

Run it from the project folder, in a second terminal next to the server:

    python -m scripts.watchdog --url http://127.0.0.1:8000 --interval 60
    python -m scripts.watchdog --url http://127.0.0.1:8000 --once    # a single check (exit code 0 = healthy)

It uses the same TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID as the API (see .env.example). Without them it
only prints the messages it would send.
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, tzinfo
from typing import Callable, Optional, Tuple

from app.alerts import AlertSettings, Alerter

HEALTH_PATH = "/api/v1/health"
DEFAULT_URL = "http://127.0.0.1:8000"
DEFAULT_INTERVAL_SECONDS = 60
DEFAULT_FAILURES = 3
DEFAULT_TIMEOUT_SECONDS = 10


def check_health(base_url: str, timeout: float = DEFAULT_TIMEOUT_SECONDS) -> Tuple[bool, str]:
    """(healthy, short reason). Never raises."""
    url = base_url.rstrip("/") + HEALTH_PATH
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            body = json.loads(response.read().decode("utf-8"))
        healthy = body.get("success") is True and (body.get("data") or {}).get("status") == "ok"
        return (True, "healthy") if healthy else (False, "unexpected health report")
    except urllib.error.HTTPError as exc:
        return False, f"HTTP {exc.code}"
    except urllib.error.URLError as exc:
        return False, f"unreachable ({getattr(exc.reason, 'strerror', None) or exc.reason})"
    except Exception as exc:  # timeouts, invalid JSON, ...
        return False, type(exc).__name__


class Watchdog:
    """Counts failed checks in a row and decides when to send the "down" and "recovered" messages."""

    def __init__(self, check: Callable[[], Tuple[bool, str]], notify: Callable[[str], bool],
                 failures_needed: int = DEFAULT_FAILURES, clock: Callable[[], float] = time.time,
                 timezone: Optional[tzinfo] = None):
        self.check = check
        self.notify = notify              # sends a message; True if it was delivered
        self.failures_needed = max(1, failures_needed)
        self.clock = clock
        self.timezone = timezone          # None = this machine's local time
        self.failures = 0
        self.down_since: Optional[float] = None
        self.alerted = False

    def _clock_time(self, timestamp: float) -> str:
        return datetime.fromtimestamp(timestamp, self.timezone).strftime("%H:%M")

    def run_once(self) -> Tuple[bool, str, Optional[str]]:
        """One health check. Returns (healthy, reason, message sent or None)."""
        healthy, reason = self.check()
        now = self.clock()
        if healthy:
            message = None
            if self.alerted:
                minutes = max(1, round((now - self.down_since) / 60))
                message = (f"[RECOVERED] SmartHost backend is back up "
                           f"(down since {self._clock_time(self.down_since)}, {minutes} min)")
                self.notify(message)
            self.failures, self.down_since, self.alerted = 0, None, False
            return True, reason, message
        self.failures += 1
        if self.down_since is None:
            self.down_since = now
        if self.failures >= self.failures_needed and not self.alerted:
            message = (f"[ALERT] SmartHost backend is down since {self._clock_time(self.down_since)} "
                       f"({self.failures} failed health checks in a row; threshold: {self.failures_needed})")
            self.alerted = self.notify(message)   # if Telegram failed, try again at the next failed check
            return False, reason, message
        return False, reason, None


def telegram_notifier() -> Callable[[str], bool]:
    """Send with the Telegram settings from the environment, or only print if they are not set."""
    alerter = Alerter(AlertSettings.from_env())
    if not alerter.enabled:
        print("Telegram alerts are off (TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID not set): messages are only printed.",
              flush=True)

    def notify(message: str) -> bool:
        print(f"  -> {message}", flush=True)
        return alerter.send(message) if alerter.enabled else True
    return notify


def main(argv: Optional[list] = None, sleep: Callable[[float], None] = time.sleep) -> int:
    parser = argparse.ArgumentParser(prog="python -m scripts.watchdog",
                                     description="Alert on Telegram when the SmartHost backend is down.")
    parser.add_argument("--url", default=DEFAULT_URL, help=f"backend base URL (default {DEFAULT_URL})")
    parser.add_argument("--interval", type=float, default=DEFAULT_INTERVAL_SECONDS,
                        help="seconds between checks (default 60)")
    parser.add_argument("--failures", type=int, default=DEFAULT_FAILURES,
                        help="failed checks in a row before alerting (default 3)")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_SECONDS,
                        help="seconds to wait for an answer (default 10)")
    parser.add_argument("--once", action="store_true", help="check once and exit (0 = healthy, 1 = not)")
    args = parser.parse_args(argv)

    watchdog = Watchdog(lambda: check_health(args.url, args.timeout), telegram_notifier(), args.failures)
    print(f"Watching {args.url.rstrip('/')}{HEALTH_PATH} every {args.interval:g} s "
          f"(alert after {watchdog.failures_needed} failed checks in a row). Stop with Ctrl+C.", flush=True)
    try:
        while True:
            healthy, reason, _ = watchdog.run_once()
            state = "healthy" if healthy else f"NOT healthy: {reason} ({watchdog.failures} in a row)"
            print(f"{datetime.now():%H:%M:%S} {state}", flush=True)
            if args.once:
                return 0 if healthy else 1
            sleep(args.interval)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
