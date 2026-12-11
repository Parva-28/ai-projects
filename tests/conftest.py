"""Shared test setup: make every project importable and build scripted model replies."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for folder in ("project1_codemap", "project2_agent", "project3_mcp", "project4_evals"):
    sys.path.insert(0, str(ROOT / folder))
sys.path.insert(0, str(ROOT))


@pytest.fixture
def make_reply():
    """Build an assistant message like the model's, optionally with tool calls [(name, args), ...]."""
    from openai.types.chat import ChatCompletionMessage

    def build(content=None, calls=()):
        tool_calls = [{"id": f"call_{index}", "type": "function",
                       "function": {"name": name, "arguments": json.dumps(args)}}
                      for index, (name, args) in enumerate(calls)]
        return ChatCompletionMessage.model_validate(
            {"role": "assistant", "content": content, "tool_calls": tool_calls or None})

    return build
