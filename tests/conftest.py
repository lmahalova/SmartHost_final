"""Shared test setup.

Telegram alerts are switched off for every test, even if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID are set
in the shell that runs pytest, so the test suite can never send a real message. tests/test_alerts.py
replaces the alerter with one that has a fake transport.
"""
import pytest

from app import alerts


@pytest.fixture(autouse=True)
def no_real_telegram(monkeypatch):
    monkeypatch.setattr(alerts, "alerter", alerts.Alerter(alerts.AlertSettings(bot_token=None, chat_id=None)))
