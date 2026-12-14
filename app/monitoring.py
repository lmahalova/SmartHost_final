"""Self-monitoring and Telegram alert rules (FR-09 "Monitoring and alerting").

The backend watches itself and sends an alert to the team's Telegram chat, through app/alerts.py, when one
of these rules fires. The defaults are the proposal's; each one can be changed with an environment
variable (see .env.example and MonitorSettings below).

    Rule (type)                  Fires when                                                   Message (first line)
    server errors (system)       5 or more HTTP 5xx responses within 1 minute                 [ALERT] API: N server errors in the last minute (threshold: 5)
    slow estimates (system)      estimate requests average more than 4 s over 5 minutes       [WARNING] Price estimates are slow (avg X.X s over 5 minutes; threshold: 4 s)
    database (system)            any SQLite query or connection error                         [ALERT] Cannot connect to the database (threshold: any error)
    price model (AI)             more than 5% of predictions fail, or the model fails to load [ALERT] Price model is failing (N% errors; threshold: 5%)
    AI explanations (AI)         more than 10% of LLM requests fail within 10 minutes         [WARNING] AI explanation service is failing (N% errors; threshold: 10%)
    estimate success (business)  under 80% of hosts' estimate requests return a price          [WARNING] Hosts are not getting prices: N% of estimates succeeded in the last
                                 within 10 minutes (at least 10 requests)                      10 minutes (threshold: 80%)
    failed logins (security)     10 failed logins for one account within 5 minutes            [ALERT] Possible password attack on user #<id>: N failed logins in 5 minutes (threshold: 10)

Every message names the metric, its current value and the threshold. Why each threshold was chosen, and
what to do when an alert arrives, is in README section 10.

"Estimate success" is the business metric: an estimate is what a host comes for. It counts estimate requests
that end with a price (2xx) against those that do not (400 and 422 invalid input, 5xx). 401, 403 and 404
are not counted: they are a missing login, a guest using a host feature, or a wrong link, not a host who
was turned away.

"Backend is down" is checked by scripts/watchdog.py instead, because a crashed server cannot report itself.

Where the data comes from:
* RequestMonitor (the middleware in main.py) logs every request and feeds the server-error and
  slow-estimate rules with each response's status and duration;
* database.connect_db() reports SQLite errors;
* accounts.login() reports failed logins;
* service.py wraps every pricing.estimate() call in tracked_prediction();
* ai_explanation.py reports every Gemini request with record_llm_result().

Each alert is sent once per incident: a rule that stays above its threshold does not send again until it
has gone back below it. On top of that, the cool-down in alerts.py (ALERT_COOLDOWN_SECONDS, 10 minutes)
stops a rule that flaps around its threshold from flooding the chat. The counters are in-memory sliding
windows: they start empty when the server starts, and each server process has its own.

Monitoring must never slow down or break a request: recording an event is a few list operations, alerts
are sent from a background thread, and any error inside monitoring is caught and logged.
"""
import functools
import hashlib
import logging
import os
import sqlite3
import threading
import time
from collections import deque
from contextlib import contextmanager
from dataclasses import dataclass, fields
from time import perf_counter
from typing import Callable, Deque, Dict, Mapping, Optional, Tuple

from . import alerts
from .errors import ApiError

logger = logging.getLogger("smarthost.monitoring")
request_logger = logging.getLogger("smarthost.requests")

# The two price-estimate endpoints timed by the slow-estimate rule (method, route template).
ESTIMATE_ROUTES = frozenset({("POST", "/api/v1/estimates"), ("GET", "/api/v1/apartments/{apt_id}/estimate")})
MAX_LOGGED_PATH = 200       # unmatched paths (404) are logged as sent, cut to this length
MAX_TRACKED_ACCOUNTS = 10_000


@dataclass(frozen=True)
class MonitorSettings:
    """Thresholds and time windows. Defaults follow the project proposal."""
    server_errors: int = 5                     # 5xx responses ...
    server_error_window: float = 60.0          # ... within this many seconds
    slow_estimate_seconds: float = 4.0         # average estimate time above this ...
    slow_estimate_window: float = 300.0        # ... over this many seconds ...
    slow_estimate_min_requests: int = 3        # ... and at least this many estimate requests
    model_error_percent: float = 5.0           # more than this share of failed predictions ...
    model_window: float = 600.0                # ... within this many seconds (the proposal gives no window) ...
    model_min_predictions: int = 20            # ... out of at least this many predictions
    llm_error_percent: float = 10.0            # more than this share of failed LLM requests ...
    llm_window: float = 600.0                  # ... within 10 minutes ...
    llm_min_requests: int = 10                 # ... out of at least this many requests
    failed_logins: int = 10                    # failed logins for one account ...
    failed_login_window: float = 300.0         # ... within 5 minutes
    estimate_success_percent: float = 80.0     # fewer than this share of estimate requests return a price ...
    estimate_success_window: float = 600.0     # ... within 10 minutes ...
    estimate_success_min_requests: int = 10    # ... out of at least this many counted requests

    @classmethod
    def from_env(cls, env: Optional[Mapping[str, str]] = None) -> "MonitorSettings":
        """Read MONITOR_* variables; a missing or invalid value keeps the default (and is logged)."""
        env = os.environ if env is None else env
        values = {}
        for field in fields(cls):
            name = ENV_VARS[field.name]
            raw = (env.get(name) or "").strip()
            if not raw:
                continue
            try:
                value = field.type(raw) if field.type is int else float(raw)
                if value < 0:
                    raise ValueError
                values[field.name] = value
            except ValueError:
                logger.warning("%s=%r is not a valid number; using %s.", name, raw, field.default)
        return cls(**values)


ENV_VARS = {
    "server_errors": "MONITOR_SERVER_ERRORS",
    "server_error_window": "MONITOR_SERVER_ERROR_WINDOW_SECONDS",
    "slow_estimate_seconds": "MONITOR_SLOW_ESTIMATE_SECONDS",
    "slow_estimate_window": "MONITOR_SLOW_ESTIMATE_WINDOW_SECONDS",
    "slow_estimate_min_requests": "MONITOR_SLOW_ESTIMATE_MIN_REQUESTS",
    "model_error_percent": "MONITOR_MODEL_ERROR_PERCENT",
    "model_window": "MONITOR_MODEL_WINDOW_SECONDS",
    "model_min_predictions": "MONITOR_MODEL_MIN_PREDICTIONS",
    "llm_error_percent": "MONITOR_LLM_ERROR_PERCENT",
    "llm_window": "MONITOR_LLM_WINDOW_SECONDS",
    "llm_min_requests": "MONITOR_LLM_MIN_REQUESTS",
    "failed_logins": "MONITOR_FAILED_LOGINS",
    "failed_login_window": "MONITOR_FAILED_LOGIN_WINDOW_SECONDS",
    "estimate_success_percent": "MONITOR_ESTIMATE_SUCCESS_PERCENT",
    "estimate_success_window": "MONITOR_ESTIMATE_SUCCESS_WINDOW_SECONDS",
    "estimate_success_min_requests": "MONITOR_ESTIMATE_SUCCESS_MIN_REQUESTS",
}

# Estimate responses that do not count toward the success rate (see the module docstring).
NOT_COUNTED_STATUSES = frozenset({401, 403, 404})


class SlidingWindow:
    """The events of the last `seconds` seconds, each with a value (a duration, or 1 for "failed")."""

    def __init__(self, seconds: float):
        self.seconds = seconds
        self._events: Deque[Tuple[float, float]] = deque()

    def add(self, now: float, value: float = 1.0) -> None:
        self._events.append((now, value))
        self.prune(now)

    def prune(self, now: float) -> None:
        while self._events and self._events[0][0] <= now - self.seconds:
            self._events.popleft()

    def values(self, now: float) -> list:
        self.prune(now)
        return [value for _, value in self._events]


Dispatch = Callable[["alerts.Alerter", "alerts.Alert"], None]


def send_in_background(alerter: "alerts.Alerter", alert: "alerts.Alert") -> None:
    """Default dispatch: deliver from a short-lived thread, so the request never waits for Telegram."""
    threading.Thread(target=alerter.deliver, args=(alert,), name="smarthost-alert", daemon=True).start()


def _percent(failed: int, total: int) -> float:
    return 100.0 * failed / total if total else 0.0


def _span(seconds: float) -> str:
    """60 -> "1 minute", 300 -> "5 minutes", 90 -> "90 seconds"."""
    if seconds >= 60 and seconds % 60 == 0:
        minutes = int(seconds // 60)
        return "1 minute" if minutes == 1 else f"{minutes} minutes"
    return f"{seconds:g} seconds"


def _never_raises(method):
    """Monitoring must never break the request that is being monitored."""
    @functools.wraps(method)
    def wrapper(*args, **kwargs):
        try:
            return method(*args, **kwargs)
        except Exception as exc:
            logger.warning("Monitoring failed in %s (%s).", method.__name__, type(exc).__name__)
            return None
    return wrapper


class Monitor:
    """In-memory counters for every rule. One instance (`monitor` below) serves the whole app."""

    def __init__(self, settings: Optional[MonitorSettings] = None, *, clock: Callable[[], float] = time.monotonic,
                 alerter: Optional["alerts.Alerter"] = None, dispatch: Dispatch = send_in_background):
        s = self.settings = settings or MonitorSettings()
        self._clock = clock
        self._alerter = alerter     # None = alerts.alerter, looked up when sending (tests replace it)
        self._dispatch = dispatch
        self._lock = threading.Lock()
        self._server_errors = SlidingWindow(s.server_error_window)
        self._estimate_times = SlidingWindow(s.slow_estimate_window)
        self._predictions = SlidingWindow(s.model_window)
        self._llm_results = SlidingWindow(s.llm_window)
        self._failed_logins: Dict[str, SlidingWindow] = {}
        self._estimate_results = SlidingWindow(s.estimate_success_window)   # value 1 = the host got a price
        self._active: set = set()   # rules that are above their threshold right now

    # ------------------------------------------------------------ events ----
    @_never_raises
    def record_request(self, method: str, route: str, status: int, duration: float) -> None:
        """Called by RequestMonitor after every HTTP request."""
        s, now, messages = self.settings, self._clock(), []
        with self._lock:
            if status >= 500:
                self._server_errors.add(now)
                count = len(self._server_errors.values(now))
                window = "minute" if s.server_error_window == 60 else f"{s.server_error_window:g} seconds"
                messages.append(self._incident(
                    "server-errors", count >= s.server_errors,
                    f"[ALERT] API: {count} server errors in the last {window} (threshold: {s.server_errors})"))
            if (method, route) in ESTIMATE_ROUTES:
                self._estimate_times.add(now, duration)
                times = self._estimate_times.values(now)
                average = sum(times) / len(times)
                slow = len(times) >= s.slow_estimate_min_requests and average > s.slow_estimate_seconds
                messages.append(self._incident(
                    "slow-estimates", slow,
                    f"[WARNING] Price estimates are slow (avg {average:.1f} s over "
                    f"{_span(s.slow_estimate_window)}; threshold: {s.slow_estimate_seconds:g} s)"))
                if status not in NOT_COUNTED_STATUSES:
                    self._estimate_results.add(now, 1.0 if 200 <= status < 300 else 0.0)
                    results = self._estimate_results.values(now)
                    success = 100.0 * sum(results) / len(results)
                    low = len(results) >= s.estimate_success_min_requests and success < s.estimate_success_percent
                    messages.append(self._incident(
                        "estimate-success", low,
                        f"[WARNING] Hosts are not getting prices: {success:.0f}% of estimates succeeded in the "
                        f"last {_span(s.estimate_success_window)} (threshold: {s.estimate_success_percent:g}%)"))
        self._send_all(messages)

    @_never_raises
    def record_prediction(self, ok: bool) -> None:
        """One call of the price model: ok=True if it returned an estimate, False if it failed."""
        s = self.settings
        self._record_rate("price-model", self._predictions, ok, s.model_min_predictions, s.model_error_percent,
                          "[ALERT] Price model is failing ({percent:.0f}% errors; threshold: "
                          f"{s.model_error_percent:g}%)")

    @_never_raises
    def record_model_load_failure(self) -> None:
        """The price model could not be loaded: alert at once (no prediction can succeed)."""
        self._send_all([("price-model-load", "[ALERT] Price model is failing (100% errors; threshold: "
                                             f"{self.settings.model_error_percent:g}%): "
                                             "the model could not be loaded")])

    @_never_raises
    def record_llm_result(self, ok: bool) -> None:
        """One request to the LLM explanation service (FR-05): ok=False if it failed or timed out."""
        s = self.settings
        self._record_rate("ai-explanations", self._llm_results, ok, s.llm_min_requests, s.llm_error_percent,
                          "[WARNING] AI explanation service is failing ({percent:.0f}% errors; threshold: "
                          f"{s.llm_error_percent:g}%)")

    @_never_raises
    def record_db_error(self, exc: BaseException) -> None:
        """A SQLite query or connection failed. Constraint violations (IntegrityError) are expected
        conflicts, such as a duplicate email, and are not reported."""
        if isinstance(exc, sqlite3.IntegrityError):
            return
        detail = f"{type(exc).__name__}: {str(exc).strip()}"[:alerts.MAX_ERROR_CHARS]
        self._send_all([("database", f"[ALERT] Cannot connect to the database (threshold: any error)\n{detail}")])

    @_never_raises
    def record_failed_login(self, account_id: Optional[str], email: str) -> None:
        """A login with a wrong password (account_id set) or an unknown email (account_id None).

        The message names the account by its id only: never the email or the password. Unknown emails
        are counted by a hash of the normalised email and reported as "unknown account".
        """
        s, now = self.settings, self._clock()
        if account_id:
            key, who = f"user:{account_id}", f"user #{account_id}"
        else:
            digest = hashlib.sha256(email.strip().lower().encode("utf-8")).hexdigest()[:16]
            key, who = f"unknown:{digest}", "unknown account"
        with self._lock:
            window = self._failed_logins.get(key)
            if window is None:
                if len(self._failed_logins) >= MAX_TRACKED_ACCOUNTS:
                    self._forget_quiet_accounts(now)
                window = self._failed_logins[key] = SlidingWindow(s.failed_login_window)
            window.add(now)
            count = len(window.values(now))
            message = self._incident(f"failed-logins:{key}", count >= s.failed_logins,
                                     f"[ALERT] Possible password attack on {who}: {count} failed logins "
                                     f"in {_span(s.failed_login_window)} (threshold: {s.failed_logins})")
        self._send_all([message])

    def stats(self) -> dict:
        """Current counts, for tests and debugging."""
        now = self._clock()
        with self._lock:
            predictions, llm = self._predictions.values(now), self._llm_results.values(now)
            return {"serverErrors": len(self._server_errors.values(now)),
                    "estimateTimes": self._estimate_times.values(now),
                    "predictions": len(predictions), "failedPredictions": int(sum(predictions)),
                    "llmRequests": len(llm), "failedLlmRequests": int(sum(llm)),
                    "estimateResults": len(self._estimate_results.values(now)),
                    "successfulEstimates": int(sum(self._estimate_results.values(now))),
                    "activeRules": sorted(self._active)}

    # ----------------------------------------------------------- helpers ----
    def _record_rate(self, rule: str, window: SlidingWindow, ok: bool, min_events: int, max_percent: float,
                     template: str) -> None:
        now = self._clock()
        with self._lock:
            window.add(now, 0.0 if ok else 1.0)
            results = window.values(now)
            percent = _percent(int(sum(results)), len(results))
            failing = len(results) >= min_events and percent > max_percent
            message = self._incident(rule, failing, template.format(percent=percent))
        self._send_all([message])

    def _incident(self, rule: str, above: bool, text: str) -> Optional[Tuple[str, str]]:
        """(rule, text) when the rule has just gone above its threshold; None otherwise. Call with the lock."""
        if not above:
            self._active.discard(rule)
            return None
        if rule in self._active:
            return None             # same incident: already reported
        self._active.add(rule)
        return rule, text

    def _forget_quiet_accounts(self, now: float) -> None:
        for key in [k for k, w in self._failed_logins.items() if not w.values(now)]:
            del self._failed_logins[key]

    def _send_all(self, messages: list) -> None:
        alerter = self._alerter or alerts.alerter
        for item in messages:
            if item is None:
                continue
            rule, text = item
            alert = alerter.prepare_message(f"rule:{rule}", text)
            if alert is not None:
                self._dispatch(alerter, alert)


# The instance the app uses. Tests replace it (see tests/conftest.py).
monitor = Monitor(MonitorSettings.from_env())


# ------------------------------------------------------------ public hooks ----
def record_prediction(ok: bool) -> None:
    monitor.record_prediction(ok)


def record_model_load_failure() -> None:
    monitor.record_model_load_failure()


def record_llm_result(ok: bool) -> None:
    monitor.record_llm_result(ok)


def record_db_error(exc: BaseException) -> None:
    monitor.record_db_error(exc)


def record_failed_login(account_id: Optional[str], email: str) -> None:
    monitor.record_failed_login(account_id, email)


@contextmanager
def _tracked(record: Callable[[bool], None]):
    try:
        yield
    except ApiError as exc:
        if exc.status >= 500:       # 4xx = the client's mistake (e.g. an unsupported city), not a failure
            record(False)
        raise
    except Exception:
        record(False)
        raise
    else:
        record(True)


def tracked_prediction():
    """Wrap one price-model call:  with monitoring.tracked_prediction(): result = pricing.estimate(f)

    Counts a success, or a failure if the call raises (except 4xx ApiErrors, which are client mistakes).
    When the trained ML model replaces the baseline formula, keep its predict() call inside this block,
    and call record_model_load_failure() if loading the model file fails.
    """
    return _tracked(lambda ok: record_prediction(ok))


def tracked_llm_call():
    """Wrap one LLM request (FR-05):  with monitoring.tracked_llm_call(): text = explain(...)

    A timeout or API error raised inside the block counts as a failure. If the code catches the error itself
    (to show a fallback text), call record_llm_result(False) instead, as app/ai_explanation.py does.
    """
    return _tracked(lambda ok: record_llm_result(ok))


# -------------------------------------------------------- request logging ----
class RequestMonitor:
    """ASGI middleware: logs every request and feeds record_request().

    Logged: method, route template, status and duration. Never logged: query strings, headers (so no
    tokens), request or response bodies.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = perf_counter()
        status = {"code": 500}          # stays 500 if the app raises: the server's error handler answers 500

        async def send_and_remember_status(message):
            if message["type"] == "http.response.start":
                status["code"] = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, send_and_remember_status)
        finally:
            _finish_request(scope, status["code"], perf_counter() - started)


def _finish_request(scope, status: int, duration: float) -> None:
    try:
        method = scope.get("method", "")
        route = alerts.route_template(scope, scope.get("path", "")[:MAX_LOGGED_PATH])
        level = logging.WARNING if status >= 500 else logging.INFO
        request_logger.log(level, "%s %s %s %.1f ms", method, route, status, duration * 1000)
        monitor.record_request(method, route, status, duration)
    except Exception as exc:
        logger.warning("Request monitoring failed (%s).", type(exc).__name__)


def configure_logging() -> None:
    """Show the backend's request and error logs in the server terminal (level: SMARTHOST_LOG_LEVEL, INFO
    by default). Does nothing if logging is already configured, for example by pytest."""
    if logging.getLogger().handlers:
        return
    app_logger = logging.getLogger("smarthost")
    if not app_logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        app_logger.addHandler(handler)
    level = (os.environ.get("SMARTHOST_LOG_LEVEL") or "INFO").strip().upper()
    app_logger.setLevel(level if isinstance(logging.getLevelName(level), int) else "INFO")
