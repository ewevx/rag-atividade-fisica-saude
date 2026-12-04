"""Tests for the composition root with fakes (no model download, no Groq call)."""

# --- Libraries ---
import pytest

# --- Project code ---
from rag_health import composition
from rag_health.agent.agent_service import AgentService
from rag_health.config import Settings
from rag_health.services.rag_service import RagService


class FakeStore:
    """Stands in for ChromaVectorStore; `size` decides whether the index looks built."""

    size = 1

    def __init__(self, embedder, path) -> None:
        """Ignore the arguments (no files are opened)."""

    def count(self) -> int:
        """Number of stored passages."""
        return self.size


@pytest.fixture
def fakes(monkeypatch):
    """Replace the heavy parts: the embedding model and the vector store."""
    monkeypatch.setattr(composition, "E5Embedder", lambda name: object())
    monkeypatch.setattr(composition, "ChromaVectorStore", FakeStore)
    FakeStore.size = 1
    return FakeStore


def test_answerer_is_the_rag_by_default(fakes, tmp_path) -> None:
    """USE_AGENT off -> the API gets the fixed RAG."""
    settings = Settings(groq_api_key="test-key", index_dir=tmp_path)

    assert isinstance(composition.build_answerer(settings), RagService)


def test_answerer_is_the_agent_when_enabled(fakes, tmp_path) -> None:
    """USE_AGENT on -> the API gets the agent."""
    settings = Settings(groq_api_key="test-key", index_dir=tmp_path, use_agent=True)

    assert isinstance(composition.build_answerer(settings), AgentService)


def test_empty_index_fails_with_a_hint(fakes, tmp_path) -> None:
    """An index that was never built stops with the command that builds it."""
    fakes.size = 0
    settings = Settings(groq_api_key="test-key", index_dir=tmp_path)

    with pytest.raises(RuntimeError, match="build_index.py"):
        composition.build_rag_service(settings)


def test_given_client_is_reused(fakes, tmp_path) -> None:
    """The evaluation passes its own client to read the token count; it must be the one used."""
    client = composition.new_groq_client(Settings(groq_api_key="test-key"))
    settings = Settings(groq_api_key="test-key", index_dir=tmp_path)

    agent = composition.build_agent_service(settings, client)

    assert agent._client is client
