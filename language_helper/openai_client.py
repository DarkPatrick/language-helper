from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from language_helper.config import Settings


class OpenAIClientError(RuntimeError):
    pass


@dataclass(slots=True)
class OpenAIResponse:
    text: str
    raw: dict[str, Any]


class OpenAIClient:
    def __init__(self, settings: Settings):
        self.settings = settings

    @property
    def available(self) -> bool:
        return bool(self.settings.enable_openai and self.settings.openai_api_key)

    def response(
        self,
        *,
        instructions: str,
        user_input: str,
        model: str | None = None,
        reasoning_effort: str = "medium",
        verbosity: str = "low",
    ) -> OpenAIResponse:
        if not self.available:
            raise OpenAIClientError("OpenAI API key is not configured.")

        payload = {
            "model": model or self.settings.openai_model,
            "input": [
                {
                    "role": "system",
                    "content": [{"type": "input_text", "text": instructions}],
                },
                {
                    "role": "user",
                    "content": [{"type": "input_text", "text": user_input}],
                },
            ],
            "reasoning": {"effort": reasoning_effort},
            "text": {"verbosity": verbosity},
        }
        request = urllib.request.Request(
            "https://api.openai.com/v1/responses",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.settings.openai_api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                raw = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            body = error.read().decode("utf-8", errors="replace")
            raise OpenAIClientError(f"OpenAI HTTP {error.code}: {body[:800]}") from error
        except (urllib.error.URLError, TimeoutError) as error:
            raise OpenAIClientError(f"OpenAI request failed: {error}") from error
        return OpenAIResponse(text=self._extract_text(raw), raw=raw)

    def _extract_text(self, raw: dict[str, Any]) -> str:
        if isinstance(raw.get("output_text"), str):
            return raw["output_text"]

        chunks: list[str] = []
        for output_item in raw.get("output", []):
            for content in output_item.get("content", []):
                text = content.get("text")
                if isinstance(text, str):
                    chunks.append(text)
        return "\n".join(chunks).strip()

