"""Google Gemini REST provider with schema validation, retry/backoff, and timeouts."""

from __future__ import annotations

import asyncio
import json
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.llm.base import (
    ANTI_INJECTION_DIRECTIVE,
    LLMError,
    LLMProvider,
    LLMTimeoutError,
    LLMValidationError,
    TokenBudgetTracker,
)

T = TypeVar("T", bound=BaseModel)

_RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class GeminiProvider(LLMProvider):
    """Server-side Gemini API provider using structured JSON output."""

    mode = "gemini"

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-2.5-flash",
        *,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        max_retries: int = 2,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if not api_key.strip():
            raise ValueError("GeminiProvider requires a non-empty server-side GEMINI_API_KEY.")
        self._api_key = api_key.strip()
        self._model = model
        self._base_url = base_url.rstrip("/")
        self._max_retries = max_retries
        self._transport = transport

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        untrusted_data: str,
        context_data: str,
        response_model: type[T],
        budget: TokenBudgetTracker,
        timeout_seconds: float,
    ) -> T:
        """Call Gemini generateContent and strictly validate output against response_model."""
        schema_json = json.dumps(response_model.model_json_schema(), ensure_ascii=True)
        full_system = f"{system_prompt}\n\n{ANTI_INJECTION_DIRECTIVE}"
        user_prompt = (
            f"Context Data (trusted system corpus/rules):\n{context_data}\n\n"
            f"Feature Input (untrusted user text):\n{untrusted_data}\n\n"
            f"Return JSON strictly conforming to this JSON Schema:\n{schema_json}"
        )

        budget.reserve(budget.estimate_tokens(full_system + user_prompt))

        url = f"{self._base_url}/models/{self._model}:generateContent"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self._api_key,
        }
        body = {
            "systemInstruction": {"parts": [{"text": full_system}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
                "maxOutputTokens": 2048,
            },
        }

        last_error: Exception | None = None
        async with httpx.AsyncClient(timeout=timeout_seconds, transport=self._transport) as client:
            for attempt in range(self._max_retries + 1):
                try:
                    response = await client.post(url, headers=headers, json=body)
                except httpx.TimeoutException as exc:
                    last_error = LLMTimeoutError(f"Gemini request timed out: {exc}")
                except httpx.HTTPError as exc:
                    last_error = LLMError(f"Gemini transport failure: {exc}")
                else:
                    if response.status_code in _RETRYABLE_STATUS_CODES:
                        last_error = LLMError(
                            f"Gemini transient HTTP {response.status_code} error."
                        )
                    elif response.status_code >= 400:
                        raise LLMError(f"Gemini rejected request with HTTP {response.status_code}.")
                    else:
                        return self._parse_response(response.json(), response_model, budget)

                if attempt < self._max_retries:
                    await asyncio.sleep(0.25 * (2**attempt))

        if isinstance(last_error, LLMTimeoutError):
            raise last_error
        raise last_error or LLMError("Gemini request failed after retries.")

    def _parse_response(
        self,
        payload: object,
        response_model: type[T],
        budget: TokenBudgetTracker,
    ) -> T:
        if not isinstance(payload, dict):
            raise LLMValidationError("Gemini response payload is not a JSON object.")

        usage = payload.get("usageMetadata")
        if isinstance(usage, dict):
            output_tokens = int(usage.get("candidatesTokenCount", 0) or 0)
            budget.record_actual(output_tokens)

        candidates = payload.get("candidates")
        if not isinstance(candidates, list) or not candidates:
            raise LLMValidationError("Gemini response contained no candidates.")
        first = candidates[0]
        if not isinstance(first, dict):
            raise LLMValidationError("Invalid Gemini candidate structure.")
        content = first.get("content")
        parts = content.get("parts") if isinstance(content, dict) else None
        if not isinstance(parts, list) or not parts or not isinstance(parts[0], dict):
            raise LLMValidationError("Gemini candidate contained no content parts.")
        raw_text = parts[0].get("text")
        if not isinstance(raw_text, str) or not raw_text.strip():
            raise LLMValidationError("Gemini returned empty response text.")

        try:
            return response_model.model_validate_json(raw_text)
        except ValidationError as exc:
            raise LLMValidationError(
                f"Gemini JSON failed {response_model.__name__} schema validation: {exc}"
            ) from exc
