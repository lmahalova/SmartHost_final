"""FR-05: an AI-written "Why this price?" explanation, from Google's Gemini API.

The price itself always comes from the trained LightGBM model (app/pricing.py). Gemini only turns the model's
numbers (the price, its range, the factors that raise or lower it and the suggestions) into two or three plain
sentences for the host. It never changes a number in the estimate.

Settings (environment variables, see .env.example):
    GEMINI_API_KEY                  key from https://aistudio.google.com/apikey; empty = AI explanations off
    GEMINI_MODEL                    default gemini-3.5-flash-lite (free tier: 15 requests a minute, 500 a day)
    GEMINI_TIMEOUT_SECONDS          default 5
    GEMINI_MAX_REQUESTS_PER_MINUTE  default 10, kept below the free-tier limit

When there is no key, this minute's budget is used up, or Gemini is slow or fails, the estimate keeps the
template summary from pricing.py and says "summarySource": "template". An estimate never fails because of the
AI. Every real request feeds the "[WARNING] AI explanation service is failing" alert (app/monitoring.py).

Only apartment details and model numbers are sent: never names, emails, tokens or IDs. On Gemini's free tier
Google may use requests to improve its products.

Check the key with:  python -m app.ai_explanation --test
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import OrderedDict, deque
from dataclasses import dataclass
from typing import Callable, Optional

from . import monitoring

logger = logging.getLogger("smarthost.ai")

API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
DEFAULT_MODEL = "gemini-3.5-flash-lite"
MAX_OUTPUT_TOKENS = 1024
MAX_SUMMARY_CHARS = 700
CACHE_SIZE = 256
MAX_FACTORS = 6

SYSTEM_PROMPT = (
    "You explain nightly price estimates to people who rent out apartments, like Airbnb hosts. "
    "Write 2 or 3 short sentences of plain English: no lists, no headings, no markdown. "
    "Use only the facts and numbers given. Do not invent numbers, places or reasons. "
    "Write every amount exactly as it is given, with its currency label. "
    "Say what raises the price most and what lowers it. "
    "If suggestions are given, end with the single best one. "
    "The price comes from a statistical model trained on past listings, so present it as an estimate, "
    "not a promise. Do not mention that you are an AI."
)

# post_json(url, headers, body, timeout) -> parsed JSON answer. Tests pass a fake one.
Transport = Callable[[str, dict, dict, float], dict]


@dataclass(frozen=True)
class AISettings:
    api_key: str = ""
    model: str = DEFAULT_MODEL
    timeout: float = 5.0
    per_minute: int = 10

    @property
    def enabled(self) -> bool:
        return bool(self.api_key)

    @classmethod
    def from_env(cls, env: Optional[dict] = None) -> "AISettings":
        env = os.environ if env is None else env

        def number(name: str, default, cast):
            try:
                value = cast((env.get(name) or "").strip())
            except ValueError:
                return default
            return value if value > 0 else default

        return cls(api_key=(env.get("GEMINI_API_KEY") or "").strip(),
                   model=(env.get("GEMINI_MODEL") or "").strip() or DEFAULT_MODEL,
                   timeout=number("GEMINI_TIMEOUT_SECONDS", 5.0, float),
                   per_minute=number("GEMINI_MAX_REQUESTS_PER_MINUTE", 10, int))


def _post_json(url: str, headers: dict, body: dict, timeout: float) -> dict:
    request = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _describe(exc: BaseException) -> str:
    """A short reason for the log. Never includes the key, the request or Gemini's full answer."""
    if isinstance(exc, urllib.error.HTTPError):
        return f"HTTP {exc.code}"
    if isinstance(exc, urllib.error.URLError):
        return f"network error ({type(exc.reason).__name__})"
    return type(exc).__name__


# ------------------------------------------------------------------ prompt ----
def _amount(value: float, result: dict) -> str:
    """The same label the website shows (frontend/src/estimateCurrency.js): '286 EUR (est.)'."""
    number = f"{round(value):,}"
    if result.get("currency") == "UNVERIFIED":
        currency = result.get("inferredCurrency")
        return f"{number} {currency} (est.)" if currency else f"{number} units"
    return f"{number} {result.get('currency')}"


def _signed(value: float, result: dict) -> str:
    return ("+" if value >= 0 else "-") + _amount(abs(value), result)


def build_prompt(result: dict) -> str:
    """The facts Gemini may use, from an estimate result (pricing.estimate). Apartment details only."""
    apt = result.get("input") or {}
    lines = [
        f"Apartment: {apt.get('propertyType')} ({apt.get('roomType')}) in {apt.get('city')}, "
        f"for {apt.get('accommodates')} guests, {apt.get('bedrooms')} bedrooms, {apt.get('beds')} beds, "
        f"{apt.get('bathrooms')} bathrooms.",
        f"Amenities: {', '.join(apt.get('amenities') or []) or 'none listed'}.",
        f"Estimated fair price: {_amount(result['estimatedPrice'], result)} per night"
        + (f" ({result['season']} season)." if result.get("season") else "."),
        f"Range from similar places: {_amount(result['priceRange']['min'], result)} to "
        f"{_amount(result['priceRange']['max'], result)}.",
        f"Confidence: {result.get('confidence')}, based on {len(result.get('comparables') or [])} similar listings.",
    ]
    factors = [f for f in result.get("factors") or [] if f.get("feature") != "modelBase"]
    factors = sorted(factors, key=lambda f: -abs(f.get("impact", 0)))[:MAX_FACTORS]
    if factors:
        lines.append("What moves the price, largest first: "
                     + "; ".join(f"{f['label']} {_signed(f['impact'], result)}" for f in factors) + ".")
    suggestions = result.get("suggestions") or []
    if suggestions:
        lines.append("Suggestions: " + "; ".join(
            f"add {s['label']} for about {_signed(s['estimatedIncrease'], result)} per night" for s in suggestions) + ".")
    return "\n".join(lines)


def clean(text: str) -> str:
    """Plain text for the website: no markdown, one paragraph, cut at a sentence end if too long."""
    text = re.sub(r"[*_#`>]+", "", text)
    text = re.sub(r"^\s*[-•]\s+", "", text, flags=re.MULTILINE)
    text = " ".join(text.split())
    if len(text) > MAX_SUMMARY_CHARS:
        cut = text[:MAX_SUMMARY_CHARS]
        end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
        text = cut[:end + 1] if end > 0 else cut.rstrip() + "…"
    return text


# --------------------------------------------------------------- explainer ----
class Explainer:
    def __init__(self, settings: Optional[AISettings] = None, transport: Optional[Transport] = None,
                 clock: Callable[[], float] = time.monotonic):
        self.settings = settings if settings is not None else AISettings.from_env()
        self._transport = transport or _post_json
        self._clock = clock
        self._lock = threading.Lock()
        self._cache: "OrderedDict[str, str]" = OrderedDict()
        self._sent: deque = deque()

    def ask(self, prompt: str) -> str:
        """One Gemini request. Raises on any problem, including an empty answer."""
        s = self.settings
        body = {
            "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"maxOutputTokens": MAX_OUTPUT_TOKENS},
        }
        headers = {"Content-Type": "application/json", "x-goog-api-key": s.api_key}
        answer = self._transport(API_URL.format(model=s.model), headers, body, s.timeout)
        parts = answer["candidates"][0]["content"]["parts"]
        text = clean(" ".join(p.get("text", "") for p in parts if not p.get("thought")))
        if not text:
            raise ValueError("empty answer")
        return text

    def _take_budget(self) -> bool:
        now = self._clock()
        while self._sent and now - self._sent[0] >= 60:
            self._sent.popleft()
        if len(self._sent) >= self.settings.per_minute:
            return False
        self._sent.append(now)
        return True

    def explain(self, result: dict) -> Optional[str]:
        """An AI explanation of an estimate result, or None to keep the template summary."""
        if not self.settings.enabled:
            return None
        prompt = build_prompt(result)
        key = hashlib.sha256(f"{self.settings.model}\n{prompt}".encode("utf-8")).hexdigest()
        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
                return self._cache[key]
            if not self._take_budget():
                logger.info("AI explanation skipped: %d requests in the last minute", self.settings.per_minute)
                return None
        try:
            text = self.ask(prompt)
        except Exception as exc:              # timeout, HTTP error, odd answer: fall back, never fail the estimate
            monitoring.record_llm_result(False)
            logger.warning("AI explanation failed: %s", _describe(exc))
            return None
        monitoring.record_llm_result(True)
        with self._lock:
            self._cache[key] = text
            while len(self._cache) > CACHE_SIZE:
                self._cache.popitem(last=False)
        return text


_explainer: Optional[Explainer] = None
_explainer_lock = threading.Lock()


def get_explainer() -> Explainer:
    """The app's explainer, built from the environment on first use."""
    global _explainer
    with _explainer_lock:
        if _explainer is None:
            _explainer = Explainer()
        return _explainer


def configure(explainer: Optional[Explainer]) -> None:
    """Replace the app's explainer (tests), or pass None to rebuild it from the environment."""
    global _explainer
    with _explainer_lock:
        _explainer = explainer


def add_ai_summary(result: dict) -> dict:
    """Replace the template summary with Gemini's when possible; mark which one the result carries."""
    try:
        text = get_explainer().explain(result)
    except Exception:                         # a bug here must never break an estimate
        logger.exception("AI explanation crashed")
        text = None
    if text:
        result["summary"] = text
    result["summarySource"] = "ai" if text else "template"
    return result


# ------------------------------------------------------------------- check ----
SAMPLE_RESULT = {
    "estimatedPrice": 286, "currency": "UNVERIFIED", "inferredCurrency": "EUR",
    "priceRange": {"min": 209, "max": 363}, "season": "spring", "confidence": "high",
    "comparables": [{}] * 5,
    "factors": [{"feature": "modelBase", "label": "Model baseline", "impact": 207},
                {"feature": "city", "label": "Location", "impact": 67},
                {"feature": "bathrooms", "label": "Bathrooms", "impact": -19},
                {"feature": "bedrooms", "label": "Bedrooms", "impact": 15},
                {"feature": "accommodates", "label": "Accommodates", "impact": 13}],
    "suggestions": [{"amenity": "Hot tub", "label": "Hot tub", "estimatedIncrease": 49}],
    "input": {"city": "Amsterdam", "propertyType": "Entire rental unit", "roomType": "Entire home/apt",
              "accommodates": 4, "bedrooms": 2, "beds": 2, "bathrooms": 1,
              "amenities": ["Wifi", "Kitchen", "Air conditioning"]},
}


def main(argv: Optional[list] = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv != ["--test"]:
        print("Usage: python -m app.ai_explanation --test")
        return 2
    settings = AISettings.from_env()
    if not settings.enabled:
        print("GEMINI_API_KEY is not set, so AI explanations are off. See .env.example.")
        return 1
    try:
        text = Explainer(settings).ask(build_prompt(SAMPLE_RESULT))
    except Exception as exc:
        print(f"Gemini ({settings.model}) did not answer: {_describe(exc)}")
        return 1
    print(f"Gemini ({settings.model}) answered:\n{text}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
