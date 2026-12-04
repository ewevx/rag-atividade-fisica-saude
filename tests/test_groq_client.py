"""Tests for GroqChatClient retries with a fake network and a fake clock (no real calls)."""

# --- Libraries ---
import httpx
import pytest

# --- Project code ---
from rag_health.generation.groq_client import GroqChatClient, LlmError

OK_BODY = {"choices": [{"message": {"content": "Resposta [1]."}}]}
# The client has no defaults for these (they live in Settings): the tests pass them explicitly
LIMITS = {"model": "openai/gpt-oss-20b", "max_tokens": 500, "timeout_seconds": 60.0,
          "max_wait_seconds": 30.0}


def make_client(responses: list[httpx.Response], max_retries: int = 4):
    """Client whose network returns `responses` in order; also returns the list of waits."""
    waits: list[float] = []
    queue = iter(responses)
    transport = httpx.MockTransport(lambda request: next(queue))
    client = GroqChatClient("test-key", transport=transport, sleep=waits.append,
                            max_retries=max_retries, **LIMITS)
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

    client = GroqChatClient("test-key", max_retries=4, transport=httpx.MockTransport(handler),
                            **LIMITS)
    client.complete([{"role": "user", "content": "oi"}])

    assert seen["body"]["model"] == "openai/gpt-oss-20b"
    assert seen["body"]["temperature"] == 0
    assert seen["auth"] == "Bearer test-key"


def test_counts_billed_tokens_and_ignores_failed_calls() -> None:
    """tokens_used adds Groq's usage.total_tokens; a 429 and a reply without usage add nothing."""
    with_usage = {**OK_BODY, "usage": {"total_tokens": 120}}
    client, _ = make_client([
        httpx.Response(429, headers={"retry-after": "1"}),
        httpx.Response(200, json=with_usage),
        httpx.Response(200, json=OK_BODY),
    ])

    client.complete([])
    client.complete([])

    assert client.tokens_used == 120


def test_empty_key_is_refused() -> None:
    """Without a key the client fails at once with a hint about .env (no request is made)."""
    with pytest.raises(ValueError, match="GROQ_API_KEY"):
        GroqChatClient("", max_retries=4, **LIMITS)


def test_empty_answer_raises() -> None:
    """A reply with blank content is an error, not an empty answer for the user."""
    blank = {"choices": [{"message": {"content": "  "}}]}
    client, _ = make_client([httpx.Response(200, json=blank)])

    with pytest.raises(LlmError, match="empty"):
        client.complete([])


def test_network_error_becomes_llm_error_without_key() -> None:
    """A connection failure is raised as LlmError and the message never holds the key."""
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom", request=request)

    client = GroqChatClient("secret-key", max_retries=4, transport=httpx.MockTransport(handler),
                            **LIMITS)

    with pytest.raises(LlmError) as error:
        client.complete([])
    assert "secret-key" not in str(error.value)


def test_tool_call_request_and_reply() -> None:
    """complete_with_tools sends the tool specs and returns the tool calls untouched."""
    import json as jsonlib
    seen = {}
    call = {"id": "c1", "type": "function",
            "function": {"name": "buscar_no_guia", "arguments": "{}"}}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = jsonlib.loads(request.content)
        message = {"content": None, "tool_calls": [call]}
        return httpx.Response(200, json={"choices": [{"message": message}]})

    client = GroqChatClient("test-key", max_retries=4, transport=httpx.MockTransport(handler),
                            **LIMITS)
    reply = client.complete_with_tools([], tools=[{"type": "function"}])

    assert seen["body"]["tools"] == [{"type": "function"}]
    assert seen["body"]["tool_choice"] == "auto"
    assert reply == {"content": None, "tool_calls": [call]}


def test_json_mode_asks_for_a_json_object() -> None:
    """The judge's client asks Groq for a JSON object."""
    import json as jsonlib
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = jsonlib.loads(request.content)
        return httpx.Response(200, json=OK_BODY)

    client = GroqChatClient("test-key", json_mode=True, max_retries=4,
                            transport=httpx.MockTransport(handler), **LIMITS)
    client.complete([])

    assert seen["body"]["response_format"] == {"type": "json_object"}
