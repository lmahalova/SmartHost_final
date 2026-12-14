"""Tests for FR-05, the AI-written "Why this price?" explanation (app/ai_explanation.py).

Gemini is never called: a fake transport records each request and returns a canned answer.
"""
import json
import logging
import urllib.error

import pytest
from fastapi.testclient import TestClient

from app import ai_explanation, alerts, monitoring
from app.ai_explanation import AISettings, Explainer
from app.main import app

client = TestClient(app)
HOST = {"Authorization": "Bearer user-a-token"}
GUEST = {"Authorization": "Bearer guest-token"}
KEY = "AIza-test-key-123"
BODY = {"city": "London", "propertyType": "Entire rental unit", "roomType": "Entire home/apt",
        "accommodates": 4, "bedrooms": 2, "beds": 2, "bathrooms": 1, "amenities": ["Wifi", "Kitchen"]}
ANSWER = "At about 150 GBP (est.) a night, this flat is priced mainly by its location. Adding a hot tub could help."


def answer(text):
    return {"candidates": [{"content": {"parts": [{"text": text}]}}]}


class FakeGemini:
    def __init__(self, reply=None, error=None):
        self.reply = answer(ANSWER) if reply is None else reply
        self.error = error
        self.calls = []

    def __call__(self, url, headers, body, timeout):
        self.calls.append({"url": url, "headers": headers, "body": body, "timeout": timeout})
        if self.error:
            raise self.error
        return self.reply


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def use(fake, clock=None, **settings):
    explainer = Explainer(AISettings(api_key=KEY, **settings), transport=fake, clock=clock or FakeClock())
    ai_explanation.configure(explainer)
    return explainer


def result(price=150, factors=None, suggestions=None, city="London"):
    return {"estimatedPrice": price, "currency": "UNVERIFIED", "inferredCurrency": "GBP",
            "priceRange": {"min": 120, "max": 180}, "season": "spring", "confidence": "high",
            "comparables": [{}, {}, {}],
            "factors": factors if factors is not None else [
                {"feature": "modelBase", "label": "Model baseline", "impact": 100},
                {"feature": "city", "label": "Location", "impact": 40},
                {"feature": "bathrooms", "label": "Bathrooms", "impact": -12}],
            "suggestions": suggestions if suggestions is not None else [
                {"amenity": "Hot tub", "label": "Hot tub", "estimatedIncrease": 30}],
            "input": dict(BODY, city=city)}


@pytest.fixture
def telegram(monkeypatch):
    sent = []
    monkeypatch.setattr(alerts, "alerter", alerts.Alerter(alerts.AlertSettings(bot_token="T", chat_id="C"),
                                                          transport=lambda url, payload: sent.append(payload)))
    return sent


# -------------------------------------------------------------- settings ----
def test_settings_from_env():
    s = AISettings.from_env({"GEMINI_API_KEY": "  k  ", "GEMINI_MODEL": "gemini-x", "GEMINI_TIMEOUT_SECONDS": "3",
                             "GEMINI_MAX_REQUESTS_PER_MINUTE": "4"})
    assert (s.api_key, s.model, s.timeout, s.per_minute, s.enabled) == ("k", "gemini-x", 3.0, 4, True)


def test_invalid_settings_keep_the_defaults():
    s = AISettings.from_env({"GEMINI_TIMEOUT_SECONDS": "soon", "GEMINI_MAX_REQUESTS_PER_MINUTE": "-2"})
    assert (s.api_key, s.model, s.timeout, s.per_minute, s.enabled) == ("", "gemini-3.5-flash-lite", 5.0, 10, False)


# ------------------------------------------------------------ the request ----
def test_without_a_key_nothing_is_sent_and_the_template_stays():
    fake = FakeGemini()
    ai_explanation.configure(Explainer(AISettings(), transport=fake))
    out = ai_explanation.add_ai_summary({**result(), "summary": "template text"})
    assert (out["summary"], out["summarySource"], fake.calls) == ("template text", "template", [])


def test_request_goes_to_gemini_with_the_key_in_a_header_only():
    fake = FakeGemini()
    assert use(fake).explain(result()) == ANSWER
    call = fake.calls[0]
    assert call["url"] == ("https://generativelanguage.googleapis.com/v1beta/models/"
                           "gemini-3.5-flash-lite:generateContent")
    assert call["headers"]["x-goog-api-key"] == KEY
    assert KEY not in call["url"] and KEY not in json.dumps(call["body"])
    assert call["timeout"] == 5.0
    assert call["body"]["generationConfig"] == {"maxOutputTokens": 1024}
    assert "temperature" not in json.dumps(call["body"])          # removed for Gemini 3.5 models
    assert "Do not invent numbers" in call["body"]["systemInstruction"]["parts"][0]["text"]


def test_prompt_holds_the_model_numbers_with_the_website_currency_label():
    prompt = ai_explanation.build_prompt(result())
    assert "Estimated fair price: 150 GBP (est.) per night (spring season)." in prompt
    assert "Range from similar places: 120 GBP (est.) to 180 GBP (est.)." in prompt
    assert "Location +40 GBP (est.); Bathrooms -12 GBP (est.)" in prompt
    assert "add Hot tub for about +30 GBP (est.) per night" in prompt
    assert "Model baseline" not in prompt


def test_prompt_sends_apartment_details_only():
    r = result()
    r.update(apartmentId="apt_101", currentPrice=65, owner="host.a@smarthost.test", token="user-a-token")
    prompt = ai_explanation.build_prompt(r)
    for private in ("apt_101", "host.a@smarthost.test", "user-a-token"):
        assert private not in prompt


def test_prompt_lists_at_most_six_factors_largest_first():
    factors = [{"feature": f"f{i}", "label": f"F{i}", "impact": i} for i in range(1, 10)]
    prompt = ai_explanation.build_prompt(result(factors=factors))
    assert "F9 +9 GBP (est.); F8 +8" in prompt and "F4" in prompt and "F3 " not in prompt


def test_answer_is_cleaned_for_the_website():
    long = "**Good news:** this flat earns well. " + "It is near the centre. " * 60
    text = ai_explanation.clean(long)
    assert text.startswith("Good news: this flat earns well.")
    assert len(text) <= 700 and text.endswith(".")
    assert ai_explanation.clean("- one\n- two") == "one two"


def test_thought_parts_are_left_out():
    fake = FakeGemini(reply={"candidates": [{"content": {"parts": [
        {"text": "thinking about it", "thought": True}, {"text": ANSWER}]}}]})
    assert use(fake).explain(result()) == ANSWER


# --------------------------------------------------------------- failures ----
@pytest.mark.parametrize("error", [
    urllib.error.HTTPError("u", 429, "Too Many Requests", {}, None),
    urllib.error.URLError(TimeoutError()),
    TimeoutError(),
])
def test_a_failed_request_keeps_the_template_and_counts_as_an_llm_failure(error):
    use(FakeGemini(error=error))
    out = ai_explanation.add_ai_summary({**result(), "summary": "template text"})
    assert (out["summary"], out["summarySource"]) == ("template text", "template")
    assert monitoring.monitor.stats()["failedLlmRequests"] == 1


@pytest.mark.parametrize("reply", [{}, {"candidates": []}, answer("   "), answer("**")])
def test_an_empty_or_odd_answer_counts_as_a_failure(reply):
    assert use(FakeGemini(reply=reply)).explain(result()) is None
    assert monitoring.monitor.stats()["failedLlmRequests"] == 1


def test_the_log_never_shows_the_key(caplog):
    use(FakeGemini(error=urllib.error.HTTPError("u", 400, f"bad key {KEY}", {}, None)))
    with caplog.at_level(logging.INFO):
        ai_explanation.add_ai_summary(result())
    assert "HTTP 400" in caplog.text and KEY not in caplog.text


def test_a_bug_in_the_explainer_never_breaks_an_estimate(monkeypatch):
    use(FakeGemini())
    def broken(self, r):
        raise RuntimeError("bug")
    monkeypatch.setattr(ai_explanation.Explainer, "explain", broken)
    assert ai_explanation.add_ai_summary({"summary": "t"})["summarySource"] == "template"


def test_ten_failures_send_the_ai_explanation_warning(telegram):
    explainer = use(FakeGemini(error=TimeoutError()), per_minute=100)
    for i in range(10):
        explainer.explain(result(price=100 + i))
    assert [p["text"].splitlines()[0] for p in telegram] == [
        "[WARNING] AI explanation service is failing (100% errors; threshold: 10%)"]


# ----------------------------------------------------- cache and budget ----
def test_the_same_estimate_is_answered_from_the_cache():
    fake = FakeGemini()
    explainer = use(fake)
    assert explainer.explain(result()) == explainer.explain(result()) == ANSWER
    assert len(fake.calls) == 1
    assert monitoring.monitor.stats()["llmRequests"] == 1


def test_a_different_estimate_asks_again():
    fake = FakeGemini()
    explainer = use(fake)
    explainer.explain(result(price=150))
    explainer.explain(result(price=151))
    assert len(fake.calls) == 2


def test_requests_over_the_minute_budget_use_the_template_without_counting_as_failures():
    fake, clock = FakeGemini(), FakeClock()
    explainer = use(fake, clock=clock, per_minute=2)
    assert explainer.explain(result(price=1)) and explainer.explain(result(price=2))
    assert explainer.explain(result(price=3)) is None
    assert len(fake.calls) == 2 and monitoring.monitor.stats()["failedLlmRequests"] == 0
    clock.now += 60
    assert explainer.explain(result(price=3)) == ANSWER


def test_cache_keeps_the_most_recent_answers(monkeypatch):
    monkeypatch.setattr(ai_explanation, "CACHE_SIZE", 2)
    fake = FakeGemini()
    explainer = use(fake, per_minute=100)
    for price in (1, 2, 3):
        explainer.explain(result(price=price))
    explainer.explain(result(price=3))        # cached
    explainer.explain(result(price=1))        # dropped from the cache, asked again
    assert len(fake.calls) == 4


# ---------------------------------------------------------- the endpoints ----
def test_estimate_endpoint_returns_the_ai_summary(market_db):
    fake = FakeGemini()
    use(fake)
    data = client.post("/api/v1/estimates", json=BODY, headers=HOST).json()["data"]
    assert (data["summary"], data["summarySource"]) == (ANSWER, "ai")
    assert f"{round(data['estimatedPrice']):,} " in fake.calls[0]["body"]["contents"][0]["parts"][0]["text"]


def test_apartment_estimate_returns_the_ai_summary_for_guests_too(market_db):
    use(FakeGemini())
    data = client.get("/api/v1/apartments/apt_101/estimate", headers=GUEST).json()["data"]
    assert (data["summary"], data["summarySource"], data["apartmentId"]) == (ANSWER, "ai", "apt_101")


def test_estimate_endpoint_keeps_working_when_gemini_is_down(market_db):
    use(FakeGemini(error=urllib.error.URLError(ConnectionRefusedError())))
    response = client.post("/api/v1/estimates", json=BODY, headers=HOST)
    data = response.json()["data"]
    assert response.status_code == 200
    assert data["summarySource"] == "template" and "LightGBM" in data["summary"]


def test_without_a_key_the_estimate_says_template(market_db):
    data = client.post("/api/v1/estimates", json=BODY, headers=HOST).json()["data"]
    assert data["summarySource"] == "template"


# ------------------------------------------------------------- the check ----
def test_check_command_without_a_key(monkeypatch, capsys):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert ai_explanation.main(["--test"]) == 1
    assert "GEMINI_API_KEY is not set" in capsys.readouterr().out


def test_check_command_reports_a_failure_without_the_key(monkeypatch, capsys):
    monkeypatch.setenv("GEMINI_API_KEY", KEY)
    monkeypatch.setattr(ai_explanation, "_post_json", FakeGemini(error=urllib.error.HTTPError("u", 403, "x", {}, None)))
    assert ai_explanation.main(["--test"]) == 1
    out = capsys.readouterr().out
    assert "did not answer: HTTP 403" in out and KEY not in out


def test_check_command_prints_the_answer(monkeypatch, capsys):
    monkeypatch.setenv("GEMINI_API_KEY", KEY)
    monkeypatch.setattr(ai_explanation, "_post_json", FakeGemini())
    assert ai_explanation.main(["--test"]) == 0
    assert ANSWER in capsys.readouterr().out
