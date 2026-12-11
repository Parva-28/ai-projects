from types import SimpleNamespace

import pytest

import llm


def fake_client(choices):
    create = lambda **request: SimpleNamespace(choices=choices)  # noqa: E731
    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))


def test_an_empty_reply_becomes_a_readable_error(monkeypatch):
    monkeypatch.setattr(llm, "get_client", lambda: fake_client([]))

    with pytest.raises(llm.LLMError, match="no answer"):
        llm.ask("hello")


def test_ask_returns_the_reply_text(monkeypatch):
    message = SimpleNamespace(content="hi there")
    monkeypatch.setattr(llm, "get_client", lambda: fake_client([SimpleNamespace(message=message)]))

    assert llm.ask("hello") == "hi there"


def test_a_missing_key_says_how_to_set_one(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    llm.get_client.cache_clear()

    with pytest.raises(llm.MissingKeyError, match="setx GEMINI_API_KEY"):
        llm.get_client()
