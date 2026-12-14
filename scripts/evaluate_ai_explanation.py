"""Measure the Gemini "Why this price?" explanation (FR-05) on a fixed test set of 15 estimates.

    python -m scripts.evaluate_ai_explanation              # needs GEMINI_API_KEY (environment or .env)

For each case the trained model makes the estimate, then Gemini is asked for the explanation exactly as the app
asks it (same prompt, same clean-up). The script checks:

* answered     Gemini returned text (otherwise the app would show the template summary);
* time         seconds for the Gemini call;
* format       plain text (no markdown), at most 700 characters, 1 to 5 sentences;
* numbers      every money amount in the text matches a number in the model's result (price, range ends,
               factor impacts, suggestion gains) within 1 unit. Small counts (< 5) such as "2 bedrooms" are
               skipped.

Results are printed and written to docs/evaluation/ai_explanation_eval.json. The script waits 6.5 s between
calls to stay under the free tier's limit. Gemini's text changes between runs, so numbers can differ a little.
"""
import argparse
import json
import os
import re
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

CITIES = ["London", "Paris", "New York City", "Barcelona", "Amsterdam", "Berlin", "Lisbon", "Sydney",
          "Toronto", "Madrid", "Istanbul", "Bangkok", "Athens", "Baku", "Boston"]
AMENITY_SETS = ["Wifi", "Kitchen", "Air conditioning", "Washer", "TV"]
OUT = ROOT / "docs" / "evaluation" / "ai_explanation_eval.json"


def test_cases() -> list:
    cases = []
    for i, city in enumerate(CITIES):
        beds = 1 + i % 3
        cases.append({"city": city, "propertyType": "Entire rental unit", "roomType": "Entire home/apt",
                      "accommodates": 2 * beds, "bedrooms": beds, "beds": beds, "bathrooms": 1 + (i % 2),
                      "amenities": AMENITY_SETS[: 2 + i % 4]})
    return cases


def load_env_file(path: Path) -> None:
    """Read GEMINI_* settings from a .env file, without overriding variables that are already set."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        m = re.match(r"^\s*(GEMINI_[A-Z_]+)\s*=\s*(.*?)\s*$", line)
        if m and m[2] and m[1] not in os.environ:
            os.environ[m[1]] = m[2].strip('"').strip("'")


def money_amounts(text: str) -> list:
    numbers = [float(n.replace(",", "")) for n in re.findall(r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)", text)]
    return [n for n in numbers if n >= 5]


def model_numbers(result: dict) -> set:
    values = [result["estimatedPrice"], result["priceRange"]["min"], result["priceRange"]["max"]]
    values += [f.get("impact", 0) for f in result.get("factors", [])]
    values += [s.get("estimatedIncrease", 0) for s in result.get("suggestions", [])]
    return {round(abs(v)) for v in values}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pause", type=float, default=6.5, help="seconds between Gemini calls (default 6.5)")
    args = parser.parse_args(argv)
    load_env_file(ROOT / ".env")
    os.environ.setdefault("SMARTHOST_MARKET_SAMPLE", "off")

    from app import ai_explanation, pricing   # after the environment is set

    explainer = ai_explanation.Explainer(ai_explanation.AISettings.from_env())
    if not explainer.settings.enabled:
        print("GEMINI_API_KEY is not set (environment or .env).")
        return 1

    rows = []
    for i, features in enumerate(test_cases(), 1):
        try:
            result = pricing.estimate(pricing.validate_estimate_input(features))
        except Exception as exc:
            rows.append({"case": i, "city": features["city"], "skipped": f"{type(exc).__name__}: {exc}"})
            print(json.dumps(rows[-1]), flush=True)
            continue
        start = time.perf_counter()
        try:
            text, error = ai_explanation.clean(explainer.ask(ai_explanation.build_prompt(result))), None
        except Exception as exc:
            text, error = None, ai_explanation._describe(exc)
        row = {"case": i, "city": features["city"], "answered": text is not None,
               "seconds": round(time.perf_counter() - start, 2), "error": error}
        if text is not None:
            allowed = model_numbers(result)
            amounts = money_amounts(text)
            wrong = [n for n in amounts if not any(abs(n - a) <= 1 for a in allowed)]
            sentences = len(re.findall(r"[.!?](\s|$)", text))
            row.update({"characters": len(text), "sentences": sentences,
                        "format_ok": len(text) <= 700 and not re.search(r"[*#`]", text) and 1 <= sentences <= 5,
                        "amounts_checked": len(amounts), "amounts_wrong": wrong, "text": text})
        rows.append(row)
        print(json.dumps({k: v for k, v in row.items() if k != "text"}), flush=True)
        time.sleep(args.pause)

    ran = [r for r in rows if "answered" in r]
    answered = [r for r in ran if r["answered"]]
    times = sorted(r["seconds"] for r in answered)
    summary = {
        "model": explainer.settings.model,
        "cases": len(rows), "ran": len(ran), "skipped": len(rows) - len(ran),
        "answered": len(answered),
        "fallback_percent": round(100 * (1 - len(answered) / len(ran)), 1) if ran else None,
        "median_seconds": statistics.median(times) if times else None,
        "max_seconds": times[-1] if times else None,
        "format_ok": sum(r["format_ok"] for r in answered),
        "amounts_checked": sum(r["amounts_checked"] for r in answered),
        "amounts_wrong": sum(len(r["amounts_wrong"]) for r in answered),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"summary": summary, "rows": rows}, indent=2, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    print("SUMMARY", json.dumps(summary))
    print(f"Written to {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
