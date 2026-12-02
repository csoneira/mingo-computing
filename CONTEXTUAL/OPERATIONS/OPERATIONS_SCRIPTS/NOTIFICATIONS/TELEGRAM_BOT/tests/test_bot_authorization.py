"""Exercise Telegram authorization without using credentials or the network."""

import importlib.util
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


@pytest.fixture
def bot_module(monkeypatch):
    script = Path(__file__).resolve().parents[1] / "mingo_analysis_bot.py"
    read_text = Path.read_text

    def fake_credentials(path, *args, **kwargs):
        if path.name == "API_TOKEN.txt":
            return "123:test-token"
        if path.name == "AUTHORIZED_USER_IDS.txt":
            return "12345\n"
        return read_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", fake_credentials)
    spec = importlib.util.spec_from_file_location("mingo_bot_test", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "bot", Mock())
    return module


@pytest.mark.parametrize(
    ("chat_type", "chat_id", "sender"),
    [("private", 999, 999), ("group", -100, 12345), ("private", 12345, 999), ("private", 12345, None)],
)
def test_unauthorized_handlers_have_no_side_effects(bot_module, monkeypatch, chat_type, chat_id, sender):
    message = SimpleNamespace(
        chat=SimpleNamespace(type=chat_type, id=chat_id),
        from_user=SimpleNamespace(id=sender) if sender is not None else None,
        text="cancel",
    )
    existing = {"step": "days"}
    bot_module.REQUESTS[chat_id] = existing
    restart = Mock()
    monkeypatch.setattr(bot_module.subprocess, "Popen", restart)
    for handler in (
        bot_module.welcome,
        bot_module.handle_restart_bot,
        bot_module.send_latest_chamber_file,
        bot_module.begin_plot_cli,
        bot_module.begin_plot_gui,
        bot_module.plot_prompt,
        bot_module.unknown,
    ):
        handler(message)
    assert bot_module.REQUESTS[chat_id] is existing
    assert not bot_module.bot.mock_calls
    restart.assert_not_called()

    bot_module.plot_callback(SimpleNamespace(
        message=message, from_user=message.from_user, id="callback", data="pm|cancel",
    ))
    bot_module.bot.answer_callback_query.assert_called_once_with("callback", "Access denied.")
    assert bot_module.REQUESTS[chat_id] is existing


def test_allowlisted_private_chat_can_start_a_plot(bot_module):
    message = SimpleNamespace(
        chat=SimpleNamespace(type="private", id=12345),
        from_user=SimpleNamespace(id=12345),
    )
    bot_module.begin_plot_cli(message)
    assert bot_module.REQUESTS[12345]["step"] == "station"
    bot_module.bot.send_message.assert_called_once()
