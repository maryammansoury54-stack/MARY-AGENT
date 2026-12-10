"""The Telegram adapter never lets the bot token reach a log line."""
import pytest
import requests

import telegram_bot

TOKEN = "123456:SECRET-token"


def test_a_failed_send_reports_the_problem_without_the_token(monkeypatch):
    def offline(url, **kwargs):
        raise requests.ConnectionError(f"Max retries exceeded with url: {url}")
    monkeypatch.setattr(telegram_bot.requests, "post", offline)

    with pytest.raises(ConnectionError) as failed:
        telegram_bot.telegram_sender(TOKEN, "42")("hello")

    assert TOKEN not in str(failed.value)
    assert "telegram" in str(failed.value).lower()
