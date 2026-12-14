"""Tests for scripts/watchdog.py: no real HTTP calls and no Telegram; checks and time are faked."""
import io
import json
import urllib.error
from datetime import datetime, timezone

import pytest

from scripts import watchdog
from scripts.watchdog import Watchdog

T0 = datetime(2026, 12, 6, 14, 5, tzinfo=timezone.utc).timestamp()     # first failed check at 14:05 UTC


class Script:
    """Plays back a list of check results, one per minute, and records the messages."""

    def __init__(self, results, notify_ok=True):
        self.results = list(results)
        self.now = T0
        self.sent = []
        self.notify_ok = notify_ok

    def check(self):
        healthy = self.results.pop(0)
        return healthy, "healthy" if healthy else "HTTP 503"

    def clock(self):
        return self.now

    def notify(self, message):
        self.sent.append(message)
        return self.notify_ok

    def run(self, dog, times):
        for _ in range(times):
            dog.run_once()
            self.now += 60


def make(script, failures=3):
    return Watchdog(script.check, script.notify, failures, clock=script.clock, timezone=timezone.utc)


def test_two_failures_are_not_enough():
    s = Script([False, False, True, False, False, True])
    s.run(make(s), 6)
    assert s.sent == []


def test_three_failures_in_a_row_alert_once_with_the_start_time():
    s = Script([False] * 6)
    s.run(make(s), 6)
    assert s.sent == ["[ALERT] SmartHost backend is down since 14:05 (3 failed health checks in a row; threshold: 3)"]


def test_one_recovered_message_when_healthy_again():
    s = Script([False] * 5 + [True, True, True])
    s.run(make(s), 8)
    assert s.sent == ["[ALERT] SmartHost backend is down since 14:05 (3 failed health checks in a row; threshold: 3)",
                      "[RECOVERED] SmartHost backend is back up (down since 14:05, 5 min)"]


def test_no_recovered_message_without_a_down_alert():
    s = Script([False, False, True])
    s.run(make(s), 3)
    assert s.sent == []


def test_a_failed_telegram_send_is_retried_at_the_next_failed_check():
    s = Script([False] * 5, notify_ok=False)
    dog = make(s)
    s.run(dog, 3)
    assert len(s.sent) == 1 and not dog.alerted
    s.notify_ok = True
    s.run(dog, 2)
    assert [m.split(" (")[0] for m in s.sent] == ["[ALERT] SmartHost backend is down since 14:05"] * 2
    assert dog.alerted


def test_a_second_outage_alerts_again():
    s = Script([False] * 3 + [True] + [False] * 3)
    s.run(make(s), 7)
    assert [m.split(" (")[0] for m in s.sent] == [
        "[ALERT] SmartHost backend is down since 14:05", "[RECOVERED] SmartHost backend is back up",
        "[ALERT] SmartHost backend is down since 14:09"]


# ------------------------------------------------------------ HTTP check ----
class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def fake_urlopen(answer):
    def urlopen(url, timeout):
        assert url == "http://127.0.0.1:8000/api/v1/health" and timeout == 10
        if isinstance(answer, Exception):
            raise answer
        return FakeResponse(json.dumps(answer).encode())
    return urlopen


@pytest.mark.parametrize("answer, expected", [
    ({"success": True, "message": "ok", "data": {"status": "ok", "database": "ok"}}, (True, "healthy")),
    ({"success": True, "data": {"status": "starting"}}, (False, "unexpected health report")),
    (urllib.error.HTTPError("u", 503, "Service Unavailable", {}, None), (False, "HTTP 503")),
    (urllib.error.URLError(ConnectionRefusedError(61, "Connection refused")), (False, "unreachable (Connection refused)")),
    (TimeoutError("timed out"), (False, "TimeoutError")),
])
def test_check_health(monkeypatch, answer, expected):
    monkeypatch.setattr(watchdog.urllib.request, "urlopen", fake_urlopen(answer))
    assert watchdog.check_health("http://127.0.0.1:8000/") == expected


def test_once_mode_exit_codes(monkeypatch, capsys):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.setattr(watchdog, "check_health", lambda url, timeout: (True, "healthy"))
    assert watchdog.main(["--once"]) == 0
    monkeypatch.setattr(watchdog, "check_health", lambda url, timeout: (False, "HTTP 503"))
    assert watchdog.main(["--once"]) == 1
    out = capsys.readouterr().out
    assert "messages are only printed" in out and "NOT healthy: HTTP 503 (1 in a row)" in out


def test_loop_sends_through_telegram_settings(monkeypatch, capsys):
    sent = []
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123456:TEST-TOKEN")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "-100")
    monkeypatch.setattr(watchdog.Alerter, "send", lambda self, text: sent.append(text) or True)
    monkeypatch.setattr(watchdog, "check_health", lambda url, timeout: (False, "unreachable"))
    sleeps = []

    def fake_sleep(seconds):
        sleeps.append(seconds)
        if len(sleeps) == 4:
            raise KeyboardInterrupt                                     # stop the endless loop
    assert watchdog.main(["--interval", "60"], sleep=fake_sleep) == 0
    assert sleeps == [60.0] * 4
    assert len(sent) == 1 and sent[0].startswith("[ALERT] SmartHost backend is down since ")
