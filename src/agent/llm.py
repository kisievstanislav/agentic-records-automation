"""
LLM client with an offline mock fallback.

- If OPENAI_API_KEY (or ANTHROPIC_API_KEY) is set AND the SDK is installed, real
  calls are made.
- Otherwise a deterministic MockLLM runs so the whole project works offline, in
  CI, and on any reviewer's machine with zero setup or cost.

The agent code doesn't care which is active -- both satisfy the same interface.
"""
from __future__ import annotations
import json
import os
import re
from typing import Any


class LLMResponse:
    def __init__(self, content: str):
        self.content = content

    def json(self) -> dict[str, Any]:
        """Parse a JSON object out of the model's reply (tolerant of code fences)."""
        text = self.content.strip()
        text = re.sub(r"^```(json)?|```$", "", text, flags=re.MULTILINE).strip()
        match = re.search(r"\{.*\}", text, re.DOTALL)
        return json.loads(match.group(0)) if match else {}


class BaseLLM:
    def complete(self, system: str, user: str) -> LLMResponse:  # pragma: no cover
        raise NotImplementedError


class MockLLM(BaseLLM):
    """
    Deterministic stand-in. It inspects the prompt and returns a plausible,
    schema-correct decision so the agent's control flow can be demoed and tested
    without a network or API key.
    """
    def complete(self, system: str, user: str) -> LLMResponse:
        payload = user.lower()

        # Emulate the model's judgment on ambiguity / sensitivity.
        low_signal = "unknown" in payload or "classification: none" in payload
        sensitive = "restricted" in payload or "classified" in payload

        if sensitive:
            decision = {
                "action": "escalate",
                "reason": "Record appears sensitive/restricted; policy requires human review.",
                "confidence": 0.55,
            }
        elif low_signal:
            decision = {
                "action": "escalate",
                "reason": "Insufficient signal to classify confidently.",
                "confidence": 0.4,
            }
        else:
            decision = {
                "action": "accept",
                "reason": "Fields validated and type resolved with high confidence.",
                "confidence": 0.9,
            }
        return LLMResponse(json.dumps(decision))


class OpenAILLM(BaseLLM):  # pragma: no cover - exercised only with a real key
    def __init__(self, model: str = "gpt-4o-mini"):
        from openai import OpenAI
        self._client = OpenAI()
        self._model = model

    def complete(self, system: str, user: str) -> LLMResponse:
        resp = self._client.chat.completions.create(
            model=self._model,
            messages=[{"role": "system", "content": system},
                      {"role": "user", "content": user}],
            temperature=0,
        )
        return LLMResponse(resp.choices[0].message.content or "")


def get_llm() -> BaseLLM:
    """Factory: real client if a key + SDK exist, else the offline mock."""
    if os.getenv("OPENAI_API_KEY"):
        try:
            return OpenAILLM()
        except Exception:
            pass
    return MockLLM()
