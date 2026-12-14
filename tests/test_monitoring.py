"""Tests for the monitoring rules (app/monitoring.py), the health endpoint and the request log.

No test talks to Telegram: alerts go to FakeTransport, and FakeClock moves time forward by hand.
"""
import logging
import sqlite3

import pytest
from fastapi.testclient import TestClient

from app import accounts, alerts, database, monitoring, pricing, service
from app.errors import ApiError
from app.main import app
from app.monitoring import Monitor, MonitorSettings

pytestmark = pytest.mark.usefixtures("demo_db")

client = TestClient(app, raise_server_exceptions=False)
HOST_A = {"Authorization": "Bearer user-a-token"}
TOKEN = "123456:TEST-TOKEN"
CHAT = "-1001234567890"
ESTIMATE_BODY = {"city": "London", "propertyType": "Entire rental unit", "roomType": "Entire home/apt",
                 "accommodates": 2, "bedrooms": 1, "beds": 1, "bathrooms": 1}


class FakeTransport:
    def __init__(self, fail=False):
        self.sent = []
        self.fail = fail

    def __call__(self, url, payload):
        if self.fail:
            raise OSError("network down")
        self.sent.append(payload["text"])


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def deliver_now(alerter, alert):
    alerter.deliver(alert)


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def transport(monkeypatch, clock):
    """Alerts on, sent to a fake Telegram; the app's monitor uses the fake clock."""
    fake = FakeTransport()
    settings = alerts.AlertSettings(bot_token=TOKEN, chat_id=CHAT, environment="test", cooldown_seconds=600)
    monkeypatch.setattr(alerts, "alerter", alerts.Alerter(settings, transport=fake, clock=clock))
    monkeypatch.setattr(monitoring, "monitor", Monitor(MonitorSettings(), clock=clock, dispatch=deliver_now))
    return fake


def rule_alerts(fake, start):
    """Only the monitoring-rule messages (not the per-error "server error" alerts)."""
    return [t for t in fake.sent if t.startswith(start)]


# ------------------------------------------------------------- settings ----
def test_settings_defaults_follow_the_proposal():
    s = MonitorSettings()
    assert (s.server_errors, s.server_error_window) == (5, 60)
    assert (s.slow_estimate_seconds, s.slow_estimate_window) == (4, 300)
    assert (s.model_error_percent, s.llm_error_percent, s.llm_window) == (5, 10, 600)
    assert (s.failed_logins, s.failed_login_window) == (10, 300)
    assert (s.estimate_success_percent, s.estimate_success_window, s.estimate_success_min_requests) == (80, 600, 10)


def test_settings_from_environment(caplog):
    s = MonitorSettings.from_env({"MONITOR_SERVER_ERRORS": "3", "MONITOR_SLOW_ESTIMATE_SECONDS": "2.5",
                                  "MONITOR_FAILED_LOGINS": "many", "MONITOR_LLM_ERROR_PERCENT": "-1"})
    assert s.server_errors == 3 and s.slow_estimate_seconds == 2.5
    assert s.failed_logins == 10 and s.llm_error_percent == 10      # invalid values keep the default
    assert "MONITOR_FAILED_LOGINS='many' is not a valid number" in caplog.text


# ------------------------------------------------------------- 1. health ----
def test_health_is_public_and_reports_ok():
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json() == {"success": True, "message": "SmartHost is healthy.",
                        "data": {"status": "ok", "database": "ok"}}


def test_health_returns_503_and_names_the_database_when_it_fails(monkeypatch, tmp_path, transport):
    monkeypatch.setenv("SMARTHOST_DB_PATH", str(tmp_path))   # a folder: SQLite cannot open it
    r = client.get("/api/v1/health")
    assert r.status_code == 503
    body = r.json()
    assert body["success"] is False and body["error"]["code"] == "SERVICE_UNAVAILABLE"
    assert body["error"]["details"][0]["field"] == "database"
    assert rule_alerts(transport, "[ALERT] Cannot connect to the database")   # rule 6 fires too


# ------------------------------------------------------- 2. server errors ----
def crash_listing(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("database is locked")
    monkeypatch.setattr(service, "list_apartments", boom)


def test_five_server_errors_in_a_minute_send_exactly_one_alert(monkeypatch, transport):
    crash_listing(monkeypatch)
    for _ in range(4):
        assert client.get("/api/v1/apartments", headers=HOST_A).status_code == 500
    assert rule_alerts(transport, "[ALERT] API") == []                  # 4: below the threshold
    for _ in range(3):
        client.get("/api/v1/apartments", headers=HOST_A)
    texts = rule_alerts(transport, "[ALERT] API")
    assert len(texts) == 1                                               # 5th error alerts, 6th and 7th do not
    assert texts[0].startswith("[ALERT] API: 5 server errors in the last minute (threshold: 5)\nSmartHost (test) · ")
    # the existing per-error alert is kept: one message for this error (then repeats are counted)
    assert len([t for t in transport.sent if "server error (test)" in t]) == 1


def test_server_errors_spread_over_more_than_a_minute_do_not_alert(clock, transport):
    m = monitoring.monitor
    for _ in range(10):
        m.record_request("GET", "/api/v1/apartments", 500, 0.01)
        clock.now += 15                                                  # 4 errors per minute at most
    assert transport.sent == []


def test_client_errors_are_not_server_errors(transport):
    for _ in range(6):
        assert client.get("/api/v1/apartments").status_code == 401
        assert client.get("/api/v1/nope", headers=HOST_A).status_code == 404
    assert transport.sent == []


def test_a_new_incident_alerts_again_but_not_within_the_cooldown(clock, transport):
    m = monitoring.monitor

    def burst():
        for _ in range(5):
            m.record_request("GET", "/x", 500, 0.01)

    burst()
    clock.now += 120                    # quiet: the first incident is over
    m.record_request("GET", "/x", 200, 0.01)
    burst()                             # second incident 2 minutes later: inside the 10-minute cool-down
    assert len(transport.sent) == 1
    clock.now += 601
    burst()
    assert len(transport.sent) == 2
    assert "Happened 1 more time since the last alert." in transport.sent[1]


def test_an_ongoing_incident_alerts_once_even_without_a_cooldown(monkeypatch, clock):
    fake = FakeTransport()
    no_cooldown = alerts.AlertSettings(bot_token=TOKEN, chat_id=CHAT, cooldown_seconds=0)
    m = Monitor(MonitorSettings(), clock=clock, alerter=alerts.Alerter(no_cooldown, transport=fake, clock=clock),
                dispatch=deliver_now)
    for _ in range(20):
        m.record_request("GET", "/x", 500, 0.01)
        clock.now += 1                  # 20 errors in 20 s: one incident, one alert
    assert len(fake.sent) == 1


# ------------------------------------------------- 3. slow price estimates ----
def test_slow_estimates_send_one_warning(clock, transport):
    m = monitoring.monitor
    for duration in (5.0, 4.5, 4.0):
        m.record_request("POST", "/api/v1/estimates", 200, duration)
        clock.now += 30
    m.record_request("GET", "/api/v1/apartments/{apt_id}/estimate", 200, 5.5)
    assert transport.sent == ["[WARNING] Price estimates are slow (avg 4.5 s over 5 minutes; threshold: 4 s)\n" + transport.sent[0].split("\n")[1]]


def test_fast_estimates_and_other_slow_routes_do_not_warn(clock, transport):
    m = monitoring.monitor
    for _ in range(10):
        m.record_request("POST", "/api/v1/estimates", 200, 3.9)
        m.record_request("GET", "/api/v1/apartments", 200, 30.0)        # slow, but not an estimate
    assert transport.sent == []


def test_old_slow_estimates_leave_the_five_minute_window(clock, transport):
    m = monitoring.monitor
    m.record_request("POST", "/api/v1/estimates", 200, 20.0)
    m.record_request("POST", "/api/v1/estimates", 200, 20.0)
    clock.now += 301
    m.record_request("POST", "/api/v1/estimates", 200, 1.0)            # only this one is in the window
    assert transport.sent == []


def test_the_middleware_times_estimate_requests(monkeypatch, transport):
    ticks = iter(range(0, 1000, 5))                                     # every request "takes" 5 s
    monkeypatch.setattr(monitoring, "perf_counter", lambda: next(ticks))
    monkeypatch.setattr(service, "estimate_price", lambda user, body: {"estimatedPrice": 50})
    for _ in range(3):
        assert client.post("/api/v1/estimates", headers=HOST_A, json=ESTIMATE_BODY).status_code == 200
    assert rule_alerts(transport, "[WARNING] Price estimates are slow (avg 5.0 s over 5 minutes; threshold: 4 s)")


# ------------------------------------------- business: estimate success ----
def test_low_estimate_success_rate_warns_once(transport):
    m = monitoring.monitor
    for status in [200] * 7 + [400] * 2:
        m.record_request("POST", "/api/v1/estimates", status, 0.1)
    assert transport.sent == []                                         # 9 requests: too few to judge
    m.record_request("POST", "/api/v1/estimates", 422, 0.1)             # 7 of 10 = 70% got a price
    assert [t.split("\n")[0] for t in transport.sent] == [
        "[WARNING] Hosts are not getting prices: 70% of estimates succeeded in the last 10 minutes "
        "(threshold: 80%)"]
    m.record_request("GET", "/api/v1/apartments/{apt_id}/estimate", 500, 0.1)
    assert len(transport.sent) == 1                                     # same incident


def test_exactly_eighty_percent_success_does_not_warn(transport):
    for status in [200] * 8 + [400] * 2:
        monitoring.monitor.record_request("POST", "/api/v1/estimates", status, 0.1)
    assert transport.sent == []


def test_logins_guests_and_wrong_links_do_not_count_as_failed_estimates(transport):
    m = monitoring.monitor
    for status in [200] * 10 + [401, 403, 404] * 5:
        m.record_request("POST", "/api/v1/estimates", status, 0.1)
    m.record_request("GET", "/api/v1/apartments", 400, 0.1)            # not an estimate
    stats = m.stats()
    assert (stats["estimateResults"], stats["successfulEstimates"]) == (10, 10)
    assert transport.sent == []


def test_old_estimate_failures_leave_the_ten_minute_window(clock, transport):
    m = monitoring.monitor
    for _ in range(10):
        m.record_request("POST", "/api/v1/estimates", 400, 0.1)
    assert len(transport.sent) == 1
    clock.now += 601
    for _ in range(10):
        m.record_request("POST", "/api/v1/estimates", 200, 0.1)
    assert m.stats()["activeRules"] == []                               # recovered: the next incident alerts again


# ------------------------------------------------------- 4. price model ----
def test_price_model_alert_above_five_percent(clock, transport):
    m = monitoring.monitor
    for ok in [True] * 18 + [False]:
        m.record_prediction(ok)
    assert transport.sent == []                                         # 19 predictions: too few to judge
    m.record_prediction(False)                                          # 2 of 20 = 10%
    assert [t.split("\n")[0] for t in transport.sent] == ["[ALERT] Price model is failing (10% errors; threshold: 5%)"]
    m.record_prediction(False)
    assert len(transport.sent) == 1                                     # same incident


def test_exactly_five_percent_does_not_alert(transport):
    for ok in [True] * 19 + [False]:
        monitoring.monitor.record_prediction(ok)                        # 1 of 20 = 5%: not more than 5%
    assert transport.sent == []


def test_model_load_failure_alerts_at_once(transport):
    monitoring.record_model_load_failure()
    assert transport.sent[0].startswith("[ALERT] Price model is failing (100% errors; threshold: 5%): the model could not be loaded")


def test_estimates_are_counted_as_predictions(monkeypatch, market_db):
    assert client.post("/api/v1/estimates", headers=HOST_A, json=ESTIMATE_BODY).status_code == 200
    assert client.get("/api/v1/apartments/apt_101/estimate", headers=HOST_A).status_code in (200, 400)

    def broken_model(features):
        raise RuntimeError("model file is corrupt")
    monkeypatch.setattr(pricing, "estimate", broken_model)
    assert client.post("/api/v1/estimates", headers=HOST_A, json=ESTIMATE_BODY).status_code == 500
    stats = monitoring.monitor.stats()
    assert stats["failedPredictions"] == 1 and stats["predictions"] >= 2


def test_client_mistakes_are_not_model_failures():
    with pytest.raises(ApiError):
        with monitoring.tracked_prediction():
            raise ApiError("VALIDATION_ERROR", "No Kaggle market data for this location.")
    with pytest.raises(ApiError):
        with monitoring.tracked_prediction():
            raise ApiError("INTERNAL_ERROR", "Market database is unavailable.")
    assert monitoring.monitor.stats()["predictions"] == 1                # only the 500 is counted
    assert monitoring.monitor.stats()["failedPredictions"] == 1


# --------------------------------------------------- 5. AI explanations ----
def test_llm_failures_above_ten_percent_warn_once(transport):
    for ok in [True] * 8 + [False] * 2:                                # 2 of 10 = 20%
        monitoring.record_llm_result(ok)
    assert [t.split("\n")[0] for t in transport.sent] == [
        "[WARNING] AI explanation service is failing (20% errors; threshold: 10%)"]


def test_llm_at_exactly_ten_percent_does_not_warn(transport):
    for ok in [True] * 9 + [False]:                                     # 1 of 10 = 10%: not more than 10%
        monitoring.record_llm_result(ok)
    assert transport.sent == []


def test_llm_failures_older_than_ten_minutes_are_forgotten(clock, transport):
    for _ in range(5):
        monitoring.record_llm_result(False)                             # 5 requests: too few to judge
    clock.now += 601
    for ok in [True] * 9 + [False]:                                     # last 10 minutes: 1 of 10 = 10%
        monitoring.record_llm_result(ok)
    assert transport.sent == []                                         # (6 of 15 = 40% without the window)


def test_tracked_llm_call_counts_errors_and_successes():
    with monitoring.tracked_llm_call():
        pass
    with pytest.raises(TimeoutError):
        with monitoring.tracked_llm_call():
            raise TimeoutError("Claude API did not answer")
    stats = monitoring.monitor.stats()
    assert (stats["llmRequests"], stats["failedLlmRequests"]) == (2, 1)


# ---------------------------------------------------------- 6. database ----
def test_database_errors_alert_with_cooldown_and_repeat_count(clock, transport):
    monitoring.record_db_error(sqlite3.OperationalError("database is locked"))
    monitoring.record_db_error(sqlite3.OperationalError("database is locked"))
    assert len(transport.sent) == 1
    assert transport.sent[0].startswith("[ALERT] Cannot connect to the database (threshold: any error)\n"
                                    "OperationalError: database is locked")
    clock.now += 601
    monitoring.record_db_error(sqlite3.OperationalError("unable to open database file"))
    assert len(transport.sent) == 2 and "Happened 1 more time" in transport.sent[1]


def test_constraint_conflicts_are_not_database_failures(transport):
    monitoring.record_db_error(sqlite3.IntegrityError("UNIQUE constraint failed: users.email"))
    r = client.post("/api/v1/auth/register", json={"name": "Host A again", "email": "host.a@smarthost.test",
                                                   "password": "secret123", "role": "host"})
    assert r.status_code == 409
    assert transport.sent == []


def test_sqlite_errors_in_queries_are_detected(transport):
    with pytest.raises(sqlite3.OperationalError):
        with database.connect_db() as conn:
            conn.execute("SELECT * FROM table_that_does_not_exist")
    assert transport.sent[0].startswith("[ALERT] Cannot connect to the database (threshold: any error)\n"
                                    "OperationalError: no such table")


def test_an_unreachable_database_alerts_and_the_api_still_answers(monkeypatch, tmp_path, transport):
    monkeypatch.setenv("SMARTHOST_DB_PATH", str(tmp_path))
    r = client.get("/api/v1/apartments", headers=HOST_A)
    assert r.status_code == 500 and r.json()["error"]["code"] == "INTERNAL_ERROR"
    assert len(rule_alerts(transport, "[ALERT] Cannot connect to the database")) == 1


# ------------------------------------------------------- 7. failed logins ----
def login(email, password):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def test_ten_failed_logins_for_one_account_alert_without_email_or_password(transport):
    for _ in range(9):
        assert login("host.a@smarthost.test", "wrong-pass-1").status_code == 401
    assert transport.sent == []
    assert login("host.a@smarthost.test", "wrong-pass-1").status_code == 401
    assert len(transport.sent) == 1
    text = transport.sent[0]
    assert text.startswith("[ALERT] Possible password attack on user #user-a: 10 failed logins in 5 minutes "
                           "(threshold: 10)\n")
    assert "host.a" not in text and "smarthost.test" not in text and "wrong-pass" not in text
    assert login("host.a@smarthost.test", "wrong-pass-1").status_code == 401
    assert len(transport.sent) == 1                                     # same incident
    assert login("host.a@smarthost.test", "demo1234").status_code == 200  # the real owner can still log in


def test_unknown_emails_are_counted_by_hash_and_called_unknown_account(transport):
    for email in ["nobody@example.com", "  Nobody@Example.COM "] * 5:    # the same email, written two ways
        monitoring.record_failed_login(None, email)
    assert [t.split("\n")[0] for t in transport.sent] == [
        "[ALERT] Possible password attack on unknown account: 10 failed logins in 5 minutes (threshold: 10)"]
    assert "nobody" not in transport.sent[0].lower() and "example" not in transport.sent[0].lower()


def test_failed_logins_for_different_accounts_or_spread_out_do_not_alert(clock, transport):
    for i in range(10):
        monitoring.record_failed_login(f"user-{i}", f"user{i}@example.com")     # 10 accounts, 1 each
    for _ in range(10):
        monitoring.record_failed_login("user-a", "host.a@smarthost.test")
        clock.now += 40                                                 # 10 in 400 s: never 10 in 5 min
    assert transport.sent == []


def test_validation_errors_are_not_failed_logins(transport):
    for _ in range(12):
        assert client.post("/api/v1/auth/login", json={"email": "host.a@smarthost.test"}).status_code == 400
    assert transport.sent == []


# ------------------------------------------------------- logging, safety ----
def test_every_request_is_logged_without_ids_queries_or_tokens(caplog):
    caplog.set_level(logging.INFO, logger="smarthost.requests")
    client.get("/api/v1/apartments/apt_101?secret=abc", headers=HOST_A)
    client.post("/api/v1/auth/login", json={"email": "host.a@smarthost.test", "password": "demo1234"})
    lines = [r.getMessage() for r in caplog.records if r.name == "smarthost.requests"]
    assert lines[0].startswith("GET /api/v1/apartments/{apt_id} 200 ") and lines[0].endswith(" ms")
    assert lines[1].startswith("POST /api/v1/auth/login 200 ")
    assert "apt_101" not in caplog.text and "secret" not in caplog.text
    assert "user-a-token" not in caplog.text and "demo1234" not in caplog.text


def test_server_errors_are_logged_as_warnings(monkeypatch, caplog):
    crash_listing(monkeypatch)
    client.get("/api/v1/apartments", headers=HOST_A)
    records = [r for r in caplog.records if r.name == "smarthost.requests"]
    assert records[-1].levelno == logging.WARNING and records[-1].getMessage().startswith("GET /api/v1/apartments 500")


def test_a_telegram_failure_never_breaks_a_request(monkeypatch, clock):
    failing = FakeTransport(fail=True)
    settings = alerts.AlertSettings(bot_token=TOKEN, chat_id=CHAT)
    monkeypatch.setattr(alerts, "alerter", alerts.Alerter(settings, transport=failing, clock=clock))
    for _ in range(10):
        assert login("host.a@smarthost.test", "wrong-pass-1").status_code == 401
    assert login("host.a@smarthost.test", "demo1234").status_code == 200


def test_a_bug_in_monitoring_never_breaks_a_request(monkeypatch, caplog):
    def broken(*args, **kwargs):
        raise ZeroDivisionError("bug")
    monkeypatch.setattr(monitoring.monitor, "_send_all", broken)
    monkeypatch.setattr(monitoring.monitor, "_clock", broken)
    assert client.get("/api/v1/health").status_code == 200
    assert login("host.a@smarthost.test", "wrong-pass-1").status_code == 401
    assert "Monitoring failed" in caplog.text


def test_alerts_are_sent_in_the_background_by_default(monkeypatch):
    fake = FakeTransport()
    alerter = alerts.Alerter(alerts.AlertSettings(bot_token=TOKEN, chat_id=CHAT), transport=fake)
    m = Monitor(MonitorSettings(), alerter=alerter)                     # default dispatch: a thread
    threads = []
    real_thread = monitoring.threading.Thread

    def recording_thread(*args, **kwargs):
        thread = real_thread(*args, **kwargs)
        threads.append(thread)
        return thread
    monkeypatch.setattr(monitoring.threading, "Thread", recording_thread)
    m.record_model_load_failure()
    for thread in threads:
        thread.join(timeout=5)
    assert len(threads) == 1 and len(fake.sent) == 1


def test_alerts_off_means_no_messages_and_no_errors():
    for _ in range(12):                                                 # conftest: alerts are switched off
        monitoring.record_failed_login("user-a", "host.a@smarthost.test")
        monitoring.record_db_error(sqlite3.OperationalError("x"))
    assert "failed-logins:user:user-a" in monitoring.monitor.stats()["activeRules"]
