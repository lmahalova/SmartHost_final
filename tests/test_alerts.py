"""Tests for the Telegram error alerts (app/alerts.py and the 500 handler in app/main.py).

No test talks to Telegram: every alerter here uses FakeTransport, which records what would be sent.
"""
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app import alerts, service
from app.main import app

pytestmark = pytest.mark.usefixtures("demo_db")

# raise_server_exceptions=False: get the 500 response the browser would get instead of the exception.
client = TestClient(app, raise_server_exceptions=False)
HOST_A = {"Authorization": "Bearer user-a-token"}
TOKEN = "123456:TEST-TOKEN"
CHAT = "-1001234567890"


class FakeTransport:
    """Records every message instead of sending it; can be told to fail."""

    def __init__(self, fail=False):
        self.sent = []
        self.fail = fail

    def __call__(self, url, payload):
        if self.fail:
            raise OSError(f"network down while calling {url}")
        self.sent.append({"url": url, **payload})


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def make_alerter(transport, clock=None, cooldown=600, env="production"):
    settings = alerts.AlertSettings(bot_token=TOKEN, chat_id=CHAT, environment=env, cooldown_seconds=cooldown)
    return alerts.Alerter(settings, transport=transport, clock=clock or FakeClock())


@pytest.fixture
def transport(monkeypatch):
    fake = FakeTransport()
    monkeypatch.setattr(alerts, "alerter", make_alerter(fake))
    return fake


def crash_listing(monkeypatch, error=RuntimeError("database is locked")):
    """Make GET /api/v1/apartments fail with an unexpected error, like a real bug would."""
    def boom(*args, **kwargs):
        raise error
    monkeypatch.setattr(service, "list_apartments", boom)


# -------------------------------------------------------------- settings ----
def test_alerts_are_off_without_token_and_chat_id():
    assert not alerts.AlertSettings.from_env({}).enabled
    assert not alerts.AlertSettings.from_env({"TELEGRAM_BOT_TOKEN": TOKEN}).enabled
    assert not alerts.AlertSettings.from_env({"TELEGRAM_CHAT_ID": CHAT}).enabled
    assert not alerts.AlertSettings.from_env({"TELEGRAM_BOT_TOKEN": "  ", "TELEGRAM_CHAT_ID": CHAT}).enabled


def test_settings_from_environment():
    s = alerts.AlertSettings.from_env({"TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_CHAT_ID": CHAT,
                                       "SMARTHOST_ENV": "staging", "ALERT_COOLDOWN_SECONDS": "30"})
    assert s.enabled and s.environment == "staging" and s.cooldown_seconds == 30
    defaults = alerts.AlertSettings.from_env({"ALERT_COOLDOWN_SECONDS": "soon"})
    assert defaults.environment == "local" and defaults.cooldown_seconds == alerts.DEFAULT_COOLDOWN_SECONDS


def test_disabled_alerter_never_calls_telegram():
    fake = FakeTransport()
    off = alerts.Alerter(alerts.AlertSettings(bot_token=None, chat_id=None), transport=fake)
    assert off.prepare(method="GET", route="/x", exc=RuntimeError("x"), request_id="r") is None
    assert off.send("hello") is False
    assert fake.sent == []


# ------------------------------------------------------- the 500 handler ----
def test_server_error_sends_one_alert_and_keeps_the_error_envelope(monkeypatch, transport):
    crash_listing(monkeypatch)
    r = client.get("/api/v1/apartments", headers=HOST_A)
    assert r.status_code == 500
    assert r.json() == {"success": False, "error": {
        "code": "INTERNAL_ERROR", "message": "An unexpected error occurred. Please try again later."}}
    request_id = r.headers["X-Request-ID"]
    assert len(request_id) == 12

    assert len(transport.sent) == 1
    message = transport.sent[0]
    assert message["url"] == f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    assert message["chat_id"] == CHAT
    text = message["text"]
    assert "SmartHost: server error (production)" in text
    assert "GET /api/v1/apartments → 500" in text
    assert "RuntimeError: database is locked" in text
    assert f"Request ID: {request_id}" in text


def test_alert_uses_the_route_template_and_hides_ids_tokens_and_queries(monkeypatch, transport):
    def boom(*args, **kwargs):
        raise KeyError("nightlyPrice")
    monkeypatch.setattr(service, "get_apartment", boom)
    r = client.get("/api/v1/apartments/apt_101?secret=abc", headers=HOST_A)
    assert r.status_code == 500
    text = transport.sent[0]["text"]
    assert "GET /api/v1/apartments/{apt_id} → 500" in text
    assert "apt_101" not in text
    assert "secret" not in text and "abc" not in text
    assert "user-a-token" not in text and "Bearer" not in text


def test_client_errors_do_not_alert(transport):
    assert client.get("/api/v1/apartments").status_code == 401          # no token
    assert client.get("/api/v1/nope", headers=HOST_A).status_code == 404  # unknown endpoint
    assert client.post("/api/v1/apartments", headers=HOST_A, content="{bad json").status_code == 400
    assert transport.sent == []


def test_server_error_without_alerts_configured_still_returns_500(monkeypatch):
    crash_listing(monkeypatch)  # conftest.py leaves the default, switched-off alerter in place
    r = client.get("/api/v1/apartments", headers=HOST_A)
    assert r.status_code == 500 and r.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "X-Request-ID" in r.headers


def test_telegram_failure_never_breaks_the_api(monkeypatch, caplog):
    failing = FakeTransport(fail=True)
    monkeypatch.setattr(alerts, "alerter", make_alerter(failing))
    crash_listing(monkeypatch)
    r = client.get("/api/v1/apartments", headers=HOST_A)
    assert r.status_code == 500 and r.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "could not be sent (OSError)" in caplog.text
    assert TOKEN not in caplog.text  # the URL with the bot token is never logged


# ----------------------------------------------------------- repeats -------
def test_same_error_is_reported_once_per_cooldown_with_a_repeat_count():
    fake, clock = FakeTransport(), FakeClock()
    alerter = make_alerter(fake, clock, cooldown=600)

    def report():
        try:
            raise RuntimeError("database is locked")
        except RuntimeError as exc:
            alert = alerter.prepare(method="GET", route="/api/v1/apartments", exc=exc, request_id="abc")
        if alert:
            alerter.deliver(alert)

    for _ in range(5):
        report()
    assert len(fake.sent) == 1                       # 1 alert, 4 repeats counted
    clock.now += 601
    report()
    assert len(fake.sent) == 2
    assert "Happened 4 more times since the last alert." in fake.sent[1]["text"]


def test_different_errors_are_reported_separately():
    fake = FakeTransport()
    alerter = make_alerter(fake)
    for method, route, error in [("GET", "/a", RuntimeError("x")), ("GET", "/b", RuntimeError("x")),
                                 ("GET", "/a", ValueError("x")), ("POST", "/a", RuntimeError("x"))]:
        alert = alerter.prepare(method=method, route=route, exc=error, request_id="r")
        alerter.deliver(alert)
    assert len(fake.sent) == 4


def test_failed_send_is_retried_on_the_next_occurrence():
    failing, clock = FakeTransport(fail=True), FakeClock()
    alerter = make_alerter(failing, clock)
    first = alerter.prepare(method="GET", route="/a", exc=RuntimeError("x"), request_id="r1")
    assert alerter.deliver(first) is False
    failing.fail = False
    second = alerter.prepare(method="GET", route="/a", exc=RuntimeError("x"), request_id="r2")
    assert second is not None and alerter.deliver(second) is True
    assert len(failing.sent) == 1


# ------------------------------------------------------- message format ----
def test_message_format_and_limits():
    when = datetime(2026, 12, 4, 15, 20, 11, tzinfo=timezone.utc)
    text = alerts.format_message(environment="production", method="POST", route="/api/v1/estimates",
                                 exc=ValueError("x" * 1000 + "\nsecond line"), location="app/pricing.py:42 in estimate",
                                 request_id="3f9c2a1b7d10", when=when, repeats=1)
    lines = text.split("\n")
    assert lines[0] == "🚨 SmartHost: server error (production)"
    assert lines[1] == "POST /api/v1/estimates → 500"
    assert lines[2].startswith("ValueError: xxx") and len(lines[2]) <= len("ValueError: ") + alerts.MAX_ERROR_CHARS
    assert lines[3] == "at app/pricing.py:42 in estimate"
    assert lines[4] == "Request ID: 3f9c2a1b7d10"
    assert lines[5] == "Time: 2026-12-04 15:20:11 UTC"
    assert lines[6] == "Happened 1 more time since the last alert."
    assert len(text) <= alerts.MAX_MESSAGE_CHARS


def test_code_location_points_into_our_app_package(monkeypatch, transport):
    crash_listing(monkeypatch)
    client.get("/api/v1/apartments", headers=HOST_A)
    location_line = [l for l in transport.sent[0]["text"].split("\n") if l.startswith("at ")][0]
    # The fake error is raised in this test file, so the deepest frame in app/ is the route in main.py.
    assert location_line.startswith("at app/main.py:") and location_line.endswith("in list_apartments")


# ---------------------------------------------------------- command line ----
def test_cli_test_message(monkeypatch, capsys):
    sent = []
    monkeypatch.setattr(alerts, "telegram_transport", lambda url, payload: sent.append(payload))
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", TOKEN)
    monkeypatch.setenv("TELEGRAM_CHAT_ID", CHAT)
    assert alerts.main(["--test"]) == 0
    assert "Test message sent." in capsys.readouterr().out
    assert sent and sent[0]["chat_id"] == CHAT and "This is a test message." in sent[0]["text"]


def test_cli_without_settings_explains_what_to_set(monkeypatch, capsys):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    assert alerts.main(["--test"]) == 1
    assert "TELEGRAM_BOT_TOKEN" in capsys.readouterr().out
