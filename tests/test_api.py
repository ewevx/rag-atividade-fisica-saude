"""Tests for the FastAPI layer with a fake service (no model, no LLM)."""

# --- Libraries ---
import pytest
from fastapi.testclient import TestClient  # runs the app in-process

from rag_health.api.app import LLM_UNAVAILABLE, TOO_MANY_REQUESTS, app
from rag_health.api.rate_limit import RateLimiter
from rag_health.domain.models import (
    Answer,
    Citation,
    GuardrailDecision,
    QuestionKind,
    RagResult,
)
from rag_health.generation.groq_client import LlmError

# --- Project code ---
from rag_health.ingestion.guide_config import GUIDE_DOCUMENT


class FakeService:
    """Returns a fixed answer, or raises LlmError when asked to."""

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.questions: list[str] = []

    def ask(self, question: str) -> RagResult:
        self.questions.append(question)
        if self.fail:
            raise LlmError("timeout")
        answer = Answer(text="Pelo menos 150 minutos por semana (p. 24-25).",
                        citations=[Citation(document=GUIDE_DOCUMENT, page_start=24, page_end=25)])
        return RagResult(answer=answer, decision=GuardrailDecision(kind=QuestionKind.ANSWERABLE))


@pytest.fixture
def client_with():
    """Return a function that gives a TestClient using the given fake service."""
    def make(service: FakeService) -> TestClient:
        app.state.rag_service = service  # lifespan keeps it instead of building the real one
        return TestClient(app)
    yield make
    del app.state.rag_service  # leave the app clean for the next test
    app.state.rate_limiter = RateLimiter(limit=0)


def test_health(client_with) -> None:
    """GET /health answers ok."""
    with client_with(FakeService()) as client:
        assert client.get("/health").json() == {"status": "ok"}


def test_ask_returns_answer_and_sources(client_with) -> None:
    """POST /ask returns the text, the kind and the cited pages."""
    service = FakeService()
    with client_with(service) as client:
        response = client.post("/ask", json={"question": "Quantos minutos por semana?"})

    assert response.status_code == 200
    body = response.json()
    assert body["refused"] is False and body["kind"] == "answerable"
    assert body["sources"] == [{"document": GUIDE_DOCUMENT, "pages": "24-25",
                                "page_start": 24, "page_end": 25}]
    assert service.questions == ["Quantos minutos por semana?"]


@pytest.mark.parametrize("payload", [{}, {"question": ""}, {"question": "a" * 501}])
def test_invalid_question_is_rejected(client_with, payload: dict) -> None:
    """Missing, empty or too long questions get 422 and never reach the service."""
    service = FakeService()
    with client_with(service) as client:
        assert client.post("/ask", json=payload).status_code == 422
    assert service.questions == []


def test_llm_failure_becomes_503(client_with) -> None:
    """If the LLM provider fails, the API answers 503 with a friendly message."""
    with client_with(FakeService(fail=True)) as client:
        response = client.post("/ask", json={"question": "Quantos minutos por semana?"})

    assert response.status_code == 503
    assert response.json()["detail"] == LLM_UNAVAILABLE


def test_too_many_requests_get_429(client_with) -> None:
    """Beyond the per-minute limit the API answers 429 and does not call the service."""
    service = FakeService()
    app.state.rate_limiter = RateLimiter(limit=1)
    with client_with(service) as client:
        first = client.post("/ask", json={"question": "Quantos minutos por semana?"})
        second = client.post("/ask", json={"question": "Quantos minutos por semana?"})

    assert first.status_code == 200
    assert second.status_code == 429 and second.json()["detail"] == TOO_MANY_REQUESTS
    assert len(service.questions) == 1
