"""Tests for GroqChatClient retries with a fake network and a fake clock (no real calls)."""

# --- Libraries ---
import httpx
import pytest

# --- Project code ---
from rag_health.generation.groq_client import GroqChatClient, LlmError

OK_BODY = {"choices": [{"message": {"content": "Resposta [1]."}}]}


def make_client(responses: list[httpx.Response], max_retries: int = 4):
    """Client whose network returns `responses` in order; also returns the list of waits."""
    waits: list[float] = []
    queue = iter(responses)
    transport = httpx.MockTransport(lambda request: next(queue))
    client = GroqChatClient("test-key", transport=transport, sleep=waits.append,
                            max_retries=max_retries)
    return client, waits


def test_returns_content() -> None:
    """A 200 answer returns the text."""
    client, waits = make_client([httpx.Response(200, json=OK_BODY)])

    assert client.complete([{"role": "user", "content": "oi"}]) == "Resposta [1]."
    assert waits == []


def test_retries_after_rate_limit_using_retry_after() -> None:
    """A 429 waits the Retry-After seconds and tries again."""
    client, waits = make_client([
        httpx.Response(429, headers={"retry-after": "7"}),
        httpx.Response(200, json=OK_BODY),
    ])

    assert client.complete([]) == "Resposta [1]."
    assert waits == [7.0]


def test_wait_is_capped_and_backoff_is_used_without_header() -> None:
    """Without Retry-After the wait doubles; a very long Retry-After is capped at 30 s."""
    client, waits = make_client([
        httpx.Response(503),
        httpx.Response(429, headers={"retry-after": "600"}),
        httpx.Response(200, json=OK_BODY),
    ])

    client.complete([])

    assert waits == [2.0, 30.0]


def test_gives_up_after_max_retries() -> None:
    """After the last retry the error is raised as LlmError, without the API key."""
    client, waits = make_client([httpx.Response(429)] * 3, max_retries=2)

    with pytest.raises(LlmError) as error:
        client.complete([])

    assert len(waits) == 2
    assert "test-key" not in str(error.value)


def test_client_errors_are_not_retried() -> None:
    """A 401 (bad key) fails at once."""
    client, waits = make_client([httpx.Response(401)])

    with pytest.raises(LlmError, match="HTTP 401"):
        client.complete([])
    assert waits == []


def test_request_body_uses_deterministic_settings() -> None:
    """The request sends the model, temperature 0 and the bearer key in the header."""
    import json as jsonlib
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = jsonlib.loads(request.content)
        seen["auth"] = request.headers["authorization"]
        return httpx.Response(200, json=OK_BODY)

    client = GroqChatClient("test-key", model="openai/gpt-oss-20b",
                            transport=httpx.MockTransport(handler))
    client.complete([{"role": "user", "content": "oi"}])

    assert seen["body"]["model"] == "openai/gpt-oss-20b"
    assert seen["body"]["temperature"] == 0
    assert seen["auth"] == "Bearer test-key"
