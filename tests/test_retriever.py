"""Tests for VectorRetriever with a fake store (step 3.1)."""

# --- Libraries ---
import pytest

from rag_health.domain.models import Chunk, RetrievedChunk

# --- Project code ---
from rag_health.ingestion.guide_config import GUIDE_DOCUMENT
from rag_health.retrieval.retriever import VectorRetriever


def hit(score: float, page: int) -> RetrievedChunk:
    """A retrieved chunk with the given score and page."""
    chunk = Chunk(text="Text.", document=GUIDE_DOCUMENT, chapter="Cap", section="Seção",
                  page_start=page, page_end=page)
    return RetrievedChunk(chunk=chunk, score=score)


class FakeStore:
    """Returns fixed hits and records the arguments of the last search."""

    def __init__(self, hits: list[RetrievedChunk]) -> None:
        self.hits = hits
        self.last_top_k: int | None = None
        self.calls = 0

    def add(self, chunks: list[Chunk]) -> None:  # not used by the retriever
        raise NotImplementedError

    def search(self, query: str, top_k: int) -> list[RetrievedChunk]:
        self.calls += 1
        self.last_top_k = top_k
        return self.hits[:top_k]


def test_passes_top_k_and_keeps_order() -> None:
    """The retriever asks for top_k passages and returns them as the store sorted them."""
    store = FakeStore([hit(0.9, 12), hit(0.8, 46), hit(0.7, 24)])

    hits = VectorRetriever(store, top_k=2).retrieve("pergunta")

    assert store.last_top_k == 2
    assert [h.chunk.page_start for h in hits] == [12, 46]


def test_min_score_drops_weak_passages() -> None:
    """With min_score, passages below it are removed."""
    store = FakeStore([hit(0.9, 12), hit(0.8, 46), hit(0.7, 24)])

    hits = VectorRetriever(store, top_k=3, min_score=0.75).retrieve("pergunta")

    assert [h.score for h in hits] == [0.9, 0.8]


def test_blank_question_does_not_search() -> None:
    """An empty or blank question returns nothing and does not touch the store."""
    store = FakeStore([hit(0.9, 12)])

    assert VectorRetriever(store, top_k=3).retrieve("   ") == []
    assert store.calls == 0


@pytest.mark.parametrize(("top_k", "min_score"), [(0, None), (3, 1.5), (3, -2.0)])
def test_invalid_configuration_raises(top_k: int, min_score: float | None) -> None:
    """top_k below 1 or a min_score outside [-1, 1] is rejected."""
    with pytest.raises(ValueError):
        VectorRetriever(FakeStore([]), top_k=top_k, min_score=min_score)
