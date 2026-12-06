"""Telegram alerts for unexpected server errors.

When the API hits an unexpected error (the HTTP 500 handler in main.py), the developers get a short
Telegram message: what failed, where in our code, on which endpoint, and a request ID. The same ID is
sent back to the client in the ``X-Request-ID`` header, so a user's bug report can be matched to the alert.

What a message never contains: request bodies, query strings or headers (so no bearer tokens or
passwords) and no account data. It only has the HTTP method, the route template
(``/api/v1/apartments/{apt_id}``), the error type, the error message cut to MAX_ERROR_CHARS, and the file
and line in our own code.

Alerts are off unless both TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID are set, so tests and teammates'
laptops never send anything. The message is sent after the 500 response has gone out, and a failure to
send is only logged: an alert must never slow the website down or break it.

The same error (same type, endpoint and code location) is reported at most once per
ALERT_COOLDOWN_SECONDS (600 s by default). Repeats in between are counted, and the next alert for that
error says how many there were, so a crash loop does not flood the chat.

The monitoring rules in app/monitoring.py (error rate, slow estimates, database, failed logins, ...) send
their messages through the same alerter, with the same cool-down: see Alerter.prepare_message().

Setup: README, section "Telegram Error Alerts". Check it with:  python -m app.alerts --test
"""
import argparse
import json
import logging
import os
import sys
import threading
import time
import traceback
import urllib.request
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, Dict, Mapping, Optional

from .config import PROJECT_NAME

logger = logging.getLogger("smarthost.alerts")

TELEGRAM_API = "https://api.telegram.org"
MAX_MESSAGE_CHARS = 4096        # Telegram's limit for one text message
MAX_ERROR_CHARS = 300           # the exception's own message is cut to this length
SEND_TIMEOUT_SECONDS = 5        # give up on Telegram after this long; the API response is already sent
DEFAULT_COOLDOWN_SECONDS = 600  # the same error is reported at most once per 10 minutes
APP_DIR = os.path.dirname(os.path.abspath(__file__))

# (url, JSON payload) -> None. Raises if the message was not delivered. Tests pass a fake one.
Transport = Callable[[str, dict], None]


@dataclass(frozen=True)
class AlertSettings:
    """Where alerts go. Read from environment variables (see .env.example)."""
    bot_token: Optional[str]
    chat_id: Optional[str]
    environment: str = "local"
    cooldown_seconds: float = DEFAULT_COOLDOWN_SECONDS

    @property
    def enabled(self) -> bool:
        return bool(self.bot_token and self.chat_id)

    @classmethod
    def from_env(cls, env: Optional[Mapping[str, str]] = None) -> "AlertSettings":
        env = os.environ if env is None else env
        raw = env.get("ALERT_COOLDOWN_SECONDS", "").strip()
        try:
            cooldown = float(raw) if raw else DEFAULT_COOLDOWN_SECONDS
        except ValueError:
            logger.warning("ALERT_COOLDOWN_SECONDS=%r is not a number; using %s s.", raw, DEFAULT_COOLDOWN_SECONDS)
            cooldown = DEFAULT_COOLDOWN_SECONDS
        return cls(bot_token=(env.get("TELEGRAM_BOT_TOKEN") or "").strip() or None,
                   chat_id=(env.get("TELEGRAM_CHAT_ID") or "").strip() or None,
                   environment=(env.get("SMARTHOST_ENV") or "").strip() or "local",
                   cooldown_seconds=max(0.0, cooldown))


@dataclass(frozen=True)
class Alert:
    """One message ready to send. `key` identifies the error for the repeat counter."""
    key: str
    text: str


def telegram_transport(url: str, payload: dict) -> None:
    """POST the payload as JSON to the Telegram Bot API (standard library only: no new dependency)."""
    request = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"),
                                     headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(request, timeout=SEND_TIMEOUT_SECONDS) as response:
        response.read()


def new_request_id() -> str:
    """Short random ID shown in the alert and in the X-Request-ID response header."""
    return uuid.uuid4().hex[:12]


def route_template(scope: Mapping, fallback_path: str) -> str:
    """The matched route with its placeholders (/api/v1/apartments/{apt_id}), not the real IDs."""
    route = scope.get("route")
    return getattr(route, "path", None) or fallback_path


def code_location(exc: BaseException) -> str:
    """Where the error was raised, preferring the deepest frame in our own app/ package."""
    frames = traceback.extract_tb(exc.__traceback__)
    if not frames:
        return "unknown location"
    ours = [f for f in frames if os.path.abspath(f.filename).startswith(APP_DIR + os.sep)]
    frame = ours[-1] if ours else frames[-1]
    if ours:
        name = "app/" + os.path.relpath(os.path.abspath(frame.filename), APP_DIR).replace(os.sep, "/")
    else:
        name = os.path.basename(frame.filename)
    return f"{name}:{frame.lineno} in {frame.name}"


def format_message(*, environment: str, method: str, route: str, exc: BaseException, location: str,
                   request_id: str, when: datetime, repeats: int = 0) -> str:
    """The alert text. Plain text (no Markdown), so nothing in an error message can break the formatting."""
    detail = str(exc).strip().replace("\n", " ")
    if len(detail) > MAX_ERROR_CHARS:
        detail = detail[:MAX_ERROR_CHARS - 1] + "…"
    lines = [
        f"🚨 {PROJECT_NAME}: server error ({environment})",
        f"{method} {route} → 500",
        f"{type(exc).__name__}: {detail}" if detail else type(exc).__name__,
        f"at {location}",
        f"Request ID: {request_id}",
        f"Time: {when.astimezone(timezone.utc):%Y-%m-%d %H:%M:%S} UTC",
    ]
    if repeats:
        lines.append(f"Happened {repeats} more time{'s' if repeats != 1 else ''} since the last alert.")
    return "\n".join(lines)[:MAX_MESSAGE_CHARS]


class Alerter:
    """Decides whether an error is worth a message, and sends it.

    prepare() runs inside the 500 handler and is cheap (no network). deliver() does the network call and
    runs after the response has been sent (a Starlette background task).
    """

    def __init__(self, settings: AlertSettings, transport: Optional[Transport] = None,
                 clock: Callable[[], float] = time.monotonic):
        self.settings = settings
        self._transport = transport  # None = telegram_transport, looked up when sending
        self._clock = clock
        self._last_sent: Dict[str, float] = {}
        self._repeats: Dict[str, int] = {}
        self._lock = threading.Lock()

    @property
    def enabled(self) -> bool:
        return self.settings.enabled

    def prepare(self, *, method: str, route: str, exc: BaseException, request_id: str,
                when: Optional[datetime] = None) -> Optional[Alert]:
        """The alert for this error, or None if alerts are off or the same error was reported recently."""
        if not self.enabled:
            return None
        location = code_location(exc)
        key = f"{type(exc).__name__} | {method} {route} | {location}"
        repeats = self._claim(key)
        if repeats is None:
            return None
        text = format_message(environment=self.settings.environment, method=method, route=route, exc=exc,
                              location=location, request_id=request_id,
                              when=when or datetime.now(timezone.utc), repeats=repeats)
        return Alert(key=key, text=text)

    def prepare_message(self, key: str, text: str, when: Optional[datetime] = None) -> Optional[Alert]:
        """An alert from a monitoring rule (app/monitoring.py): `text` is the rule's own message.

        Same cool-down and repeat counting as prepare(), per `key`. None if alerts are off or this rule
        was reported recently. A second line says where and when, like the server-error alerts.
        """
        if not self.enabled:
            return None
        repeats = self._claim(key)
        if repeats is None:
            return None
        when = when or datetime.now(timezone.utc)
        lines = [text, f"{PROJECT_NAME} ({self.settings.environment}) · "
                       f"{when.astimezone(timezone.utc):%Y-%m-%d %H:%M:%S} UTC"]
        if repeats:
            lines.append(f"Happened {repeats} more time{'s' if repeats != 1 else ''} since the last alert.")
        return Alert(key=key, text="\n".join(lines)[:MAX_MESSAGE_CHARS])

    def _claim(self, key: str) -> Optional[int]:
        """Mark `key` as reported now. None if it was reported within the cool-down (the repeat is counted);
        otherwise the number of repeats since its last alert."""
        now = self._clock()
        with self._lock:
            last = self._last_sent.get(key)
            if last is not None and now - last < self.settings.cooldown_seconds:
                self._repeats[key] = self._repeats.get(key, 0) + 1
                return None
            self._last_sent[key] = now
            return self._repeats.pop(key, 0)

    def deliver(self, alert: Alert) -> bool:
        """Send a prepared alert. Never raises. If sending fails, the error is not marked as reported,
        so its next occurrence tries again."""
        if self.send(alert.text):
            return True
        with self._lock:
            self._last_sent.pop(alert.key, None)
        return False

    def send(self, text: str) -> bool:
        """Send one plain-text message to the configured chat. Never raises; True if Telegram accepted it."""
        if not self.enabled:
            return False
        url = f"{TELEGRAM_API}/bot{self.settings.bot_token}/sendMessage"
        payload = {"chat_id": self.settings.chat_id, "text": text[:MAX_MESSAGE_CHARS]}
        try:
            (self._transport or telegram_transport)(url, payload)
            return True
        except Exception as exc:  # an alert must never break the API
            # Only the type: the exception text could contain the URL, and the URL contains the bot token.
            logger.warning("Telegram alert could not be sent (%s).", type(exc).__name__)
            return False


# The instance main.py uses. Tests replace it (see tests/conftest.py).
alerter = Alerter(AlertSettings.from_env())


def main(argv: Optional[list] = None) -> int:
    """Command line: python -m app.alerts --test sends a test message to check the setup."""
    parser = argparse.ArgumentParser(prog="python -m app.alerts",
                                     description="Check the SmartHost Telegram error alerts.")
    parser.add_argument("--test", action="store_true", help="send a test message to TELEGRAM_CHAT_ID")
    args = parser.parse_args(argv)
    if not args.test:
        parser.print_help()
        return 0
    settings = AlertSettings.from_env()
    if not settings.enabled:
        print("Alerts are off: set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID first (see .env.example).")
        return 1
    ok = Alerter(settings).send(f"✅ {PROJECT_NAME} error alerts are set up ({settings.environment}). "
                                f"This is a test message.")
    print("Test message sent." if ok else "Could not send the test message: check the token, the chat ID, "
                                          "and that you have pressed Start in the chat with the bot.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
