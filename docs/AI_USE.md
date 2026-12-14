# AI-use disclosure

This page lists every AI tool used to build SmartHost and every AI inside the product: where each was used, and
how we checked what it produced. 

## AI tools used while building the project

| Tool | Where we used it | How we checked the output |
|---|---|---|
| Claude Code (Anthropic) | Help writing and reviewing code (backend, frontend, monitoring and alerts), tests, documentation (README, `docs/`), the measurement scripts in `scripts/evaluate_*.py`, and the presentation slides | We read every change before committing it ourselves; the full test suite (`python -m pytest`) and CI (tests + frontend build) must pass before merging; we ran the app by hand for each use case; we re-ran the measurement scripts and compared the numbers |

## AI inside SmartHost

| AI | What it does | How it is checked |
|---|---|---|
| LightGBM price models (trained by us: `ml/`, `models/`) | Predict the nightly price; TreeSHAP explains each price | Measured on 20,886 test listings never used in training: MAE 69.7, R² 0.67 (`models/model_metadata.json`). Input is validated first; failures raise an alert |
| Baku synthetic model (`models/price_baku_synthetic.txt`) | Baku prices, trained on simulated prices because no Baku listings were available | Checked on 92 real Baku Airbnb listings: MAE 52.4 AZN against 59.6 for always guessing the Baku median; it under-prices 69 of 92, so the app marks Baku prices as low confidence (`scripts/evaluate_baku_model.py`, `docs/evaluation/baku_model_check.json`) |
| Google Gemini (`app/ai_explanation.py`) | Writes the "Why this price?" text from the model's numbers; never sets the price | 15 fixed test estimates: 15 answered, 0 of 83 money amounts in the text differed from the model, median 0.93 s (`scripts/evaluate_ai_explanation.py`, `docs/evaluation/ai_explanation_eval.json`). The text is cleaned (plain text, at most 700 characters); on any failure the page shows a template summary and the failure counts toward the AI alert |

## Rules we followed

- The API key is only in the backend's `.env` file (git-ignored); the browser never receives it.
- Only apartment details and model numbers are sent to Gemini: never names, emails, tokens or IDs.
- The price always comes from our trained model, never from an LLM.
