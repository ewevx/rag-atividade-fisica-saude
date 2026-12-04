"""Groq chat client (implements the ChatClient contract) over Groq's OpenAI-compatible API."""

# --- Libraries ---
import time  # time: waits between retries
from collections.abc import Callable

import httpx  # httpx: HTTP client

# --- Project code ---
from rag_health.domain.errors import LlmError  # raised here, handled by the API

__all__ = ["GroqChatClient", "LlmError"]

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
RETRY_STATUS = {429, 500, 502, 503, 504}  # rate limit and temporary server errors
# gpt-oss thinks before answering: low effort is enough, and only the final answer is returned
DEFAULT_REASONING = {"reasoning_effort": "low", "include_reasoning": False}


class GroqChatClient:
    """Calls a Groq chat model with deterministic settings."""

    def __init__(
        self,
        api_key: str,
        *,
        model: str,
        max_tokens: int,
        timeout_seconds: float,
        max_retries: int,
        max_wait_seconds: float,
        reasoning: dict | None = None,
        json_mode: bool = False,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        """Store the settings. The key comes from the environment (.env), never from code.

        model, max_tokens and the retry policy have no defaults here: their values live in
        config.py (Settings) and are passed by composition.py or the evaluation scripts.

        max_retries / max_wait_seconds: on a rate limit (429) or a temporary server error the
        request is repeated, waiting what Groq asks for (Retry-After) up to max_wait_seconds.
        reasoning: model-specific reasoning settings (default: gpt-oss, low effort, hidden).
        json_mode: ask the model for a JSON object (used by the evaluation judge).
        transport and sleep exist so tests can fake the network and the clock.
        """
        if not api_key:
            raise ValueError("api_key is empty: set GROQ_API_KEY in the .env file")
        self._api_key = api_key
        self._model = model
        self._max_tokens = max_tokens
        self._max_retries = max_retries
        self._max_wait = max_wait_seconds
        self._reasoning = reasoning if reasoning is not None else DEFAULT_REASONING
        self._json_mode = json_mode
        self._sleep = sleep
        self._http = httpx.Client(timeout=timeout_seconds, transport=transport)
        self.tokens_used = 0  # running total of tokens Groq billed to this client (prompt + answer)

    def complete(self, messages: list[dict[str, str]]) -> str:
        """Send the conversation and return the reply text; raise LlmError on failure."""
        message = self._post(self._payload(messages))
        content = message.get("content")
        if not content or not content.strip():
            raise LlmError("Groq returned an empty answer")
        return content.strip()

    def complete_with_tools(self, messages: list[dict], tools: list[dict]) -> dict:
        """Send the conversation with tool specs; return the assistant message.

        The message may hold tool calls instead of text.
        """
        payload = self._payload(messages)
        payload.update({"tools": tools, "tool_choice": "auto"})
        message = self._post(payload)
        return {"content": message.get("content"), "tool_calls": message.get("tool_calls")}

    def _payload(self, messages: list[dict]) -> dict:
        """Request body shared by both calls (deterministic settings)."""
        payload = {
            "model": self._model,
            "messages": messages,
            "temperature": 0,  # same question -> same answer as far as the model allows
            "max_completion_tokens": self._max_tokens,
            **self._reasoning,
        }
        if self._json_mode:
            payload["response_format"] = {"type": "json_object"}
        return payload

    def _post(self, payload: dict) -> dict:
        """POST with retries on rate limits and temporary errors; return the assistant message."""
        headers = {"Authorization": f"Bearer {self._api_key}"}
        for attempt in range(self._max_retries + 1):
            try:
                response = self._http.post(GROQ_URL, headers=headers, json=payload)
            except httpx.HTTPError as error:
                # The key is never included in the message
                raise LlmError(f"Groq request failed: {type(error).__name__}") from error
            if response.status_code in RETRY_STATUS and attempt < self._max_retries:
                self._sleep(self._wait_seconds(response, attempt))
                continue  # try again
            self.tokens_used += _billed_tokens(response)
            return self._parse(response)
        raise LlmError("Groq request failed after retries")  # not reached: loop returns or raises

    def _wait_seconds(self, response: httpx.Response, attempt: int) -> float:
        """Seconds to wait: Groq's Retry-After header if present, else 2, 4, 8... seconds."""
        try:
            wait = float(response.headers.get("retry-after", ""))
        except ValueError:
            wait = 2.0 ** (attempt + 1)
        return min(max(wait, 0.5), self._max_wait)

    @staticmethod
    def _parse(response: httpx.Response) -> dict:
        """Extract the assistant message, or raise LlmError for HTTP errors and bad bodies."""
        if response.status_code >= 400:
            try:  # Groq's error code (e.g. tool_use_failed) helps debugging; it never holds the key
                code = response.json()["error"].get("code", "")
            except (ValueError, KeyError, AttributeError):
                code = ""
            raise LlmError(f"Groq request failed: HTTP {response.status_code} {code}".strip())
        try:
            return response.json()["choices"][0]["message"]
        except (KeyError, IndexError, ValueError) as error:
            raise LlmError("Groq returned an unexpected response") from error


def _billed_tokens(response: httpx.Response) -> int:
    """Total tokens Groq reports in a successful reply (0 when the reply has no usage block)."""
    if response.status_code >= 400:
        return 0
    try:
        return int(response.json()["usage"]["total_tokens"])
    except (ValueError, KeyError, TypeError):
        return 0
