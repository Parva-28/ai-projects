"""Shared model access for all four projects.

Every project talks to the model through `chat` or `ask` here, so switching
provider means changing environment variables, not code. It speaks the
OpenAI-compatible chat API, which Gemini also offers.

Environment variables:
    GEMINI_API_KEY   your key (LLM_API_KEY also works). Get a free one at
                     https://aistudio.google.com/api-keys, then on Windows run
                     setx GEMINI_API_KEY "your-key" and open a new terminal.
    LLM_MODEL        model name, default below. On rate limits try a lighter
                     model such as gemini-3.5-flash-lite.
    LLM_BASE_URL     any OpenAI-compatible endpoint; defaults to Gemini's.
"""
from __future__ import annotations

import os
from functools import lru_cache
from typing import Any

import openai
from openai import OpenAI

GEMINI_OPENAI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
DEFAULT_MODEL = "gemini-4-hydrogen"

BASE_URL = os.environ.get("LLM_BASE_URL", GEMINI_OPENAI_URL)
MODEL = os.environ.get("LLM_MODEL", DEFAULT_MODEL)


class LLMError(RuntimeError):
    """A problem reaching the model, with a message that is safe to show the user."""


class MissingKeyError(LLMError):
    """No API key is set."""


@lru_cache(maxsize=1)
def get_client() -> OpenAI:
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("LLM_API_KEY")
    if not api_key:
        raise MissingKeyError(
            "No API key found. Run: setx GEMINI_API_KEY \"your-key\" and open a new terminal."
        )
    return OpenAI(api_key=api_key, base_url=BASE_URL)


def chat(messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None):
    """Send a conversation and return the assistant's reply message.

    The reply may hold `tool_calls` instead of text when `tools` are offered.
    """
    request: dict[str, Any] = {"model": MODEL, "messages": messages}
    if tools:
        request["tools"] = tools
    try:
        response = get_client().chat.completions.create(**request)
    except openai.RateLimitError as exc:
        raise LLMError(
            f"Rate limit reached for {MODEL}. Wait a minute, or set LLM_MODEL to a lighter model."
        ) from exc
    except openai.AuthenticationError as exc:
        raise LLMError("The API key was rejected. Check GEMINI_API_KEY.") from exc
    except openai.APIError as exc:
        raise LLMError(f"The model call to {MODEL} failed: {exc}") from exc
    if not response.choices:
        raise LLMError("The model returned no answer (it may have been blocked by a safety filter).")
    return response.choices[0].message


def ask(prompt: str, system: str = "You are a helpful assistant.") -> str:
    """One question in, one text answer out."""
    reply = chat([
        {"role": "system", "content": system},
        {"role": "user", "content": prompt},
    ])
    return reply.content or ""
