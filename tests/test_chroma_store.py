"""Tests for ChromaVectorStore with a fake embedder (fast, no model download)."""

# --- Libraries ---
import uuid  # uuid: unique collection names so in-memory tests do not share data
from pathlib import Path

import pytest

from rag_health.domain.models import Chunk

# --- Project code ---
from rag_health.ingestion.guide_config import GUIDE_DOCUMENT
from rag_health.retrieval.chroma_store import ChromaVectorStore

# Small vocabulary used by the fake embedder: each word is one dimension of the vector
VOCAB = ["adulto", "criança", "idoso", "gestante", "minutos", "horas", "equilíbrio"]


class FakeEmbedder:
    """Deterministic embedder: counts vocabulary words, so similar texts share words."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed every text the same way as a query."""
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        """One dimension per vocabulary word, plus 0.01 so the vector is never all zeros."""
        lowered = text.lower()
        return [lowered.count(word) + 0.01 for word in VOCAB]


def make_chunk(text: str, chapter: str, page_start: int, page_end: int | None = None) -> Chunk:
    """Build a chunk with the given text, chapter and pages."""
    return Chunk(
        text=text, document=GUIDE_DOCUMENT, chapter=chapter, section="Seção",
        page_start=page_start, page_end=page_end or page_start,
    )


def new_store() -> ChromaVectorStore:
    """In-memory store with a unique collection name (isolated from the other tests)."""
    return ChromaVectorStore(FakeEmbedder(), collection_name=f"test_{uuid.uuid4().hex}")


@pytest.fixture
def chunks() -> list[Chunk]:
    """Three chunks about different audiences."""
    return [
        make_chunk("Adulto: 150 minutos por semana.", "Capítulo 4", 24, 25),
        make_chunk("Criança de 3 a 5 anos: 3 horas por dia.", "Capítulo 2", 12, 13),
        make_chunk("Idoso: exercícios de equilíbrio.", "Capítulo 5", 30),
    ]


def test_search_returns_closest_chunk_with_metadata(chunks: list[Chunk]) -> None:
    """The best hit is the matching chunk, with chapter and page range preserved."""
    store = new_store()
    store.add(chunks)

    best = store.search("quantas horas para uma criança?", top_k=3)[0]

    assert best.chunk.chapter == "Capítulo 2"
    assert (best.chunk.page_start, best.chunk.page_end) == (12, 13)
    assert best.chunk.text == chunks[1].text  # plain text, without the chapter prefix


def test_results_are_sorted_by_score(chunks: list[Chunk]) -> None:
    """Scores go from highest to lowest."""
    store = new_store()
    store.add(chunks)

    scores = [hit.score for hit in store.search("adulto minutos", top_k=3)]

    assert scores == sorted(scores, reverse=True)


def test_adding_twice_does_not_duplicate(chunks: list[Chunk]) -> None:
    """Re-indexing the same chunks keeps one copy of each."""
    store = new_store()
    store.add(chunks)
    store.add(chunks)

    assert store.count() == 3


def test_top_k_larger_than_index_returns_everything(chunks: list[Chunk]) -> None:
    """Asking for more results than exist returns all chunks, without error."""
    store = new_store()
    store.add(chunks)

    assert len(store.search("idoso", top_k=10)) == 3


def test_empty_index_and_invalid_top_k() -> None:
    """An empty index returns no results; top_k below 1 is rejected."""
    store = new_store()

    assert store.search("qualquer coisa", top_k=3) == []
    with pytest.raises(ValueError):
        store.search("qualquer coisa", top_k=0)


def test_persistent_index_survives_reopening(chunks: list[Chunk], tmp_path: Path) -> None:
    """With a path, the index is saved to disk and can be opened again."""
    ChromaVectorStore(FakeEmbedder(), path=tmp_path).add(chunks)

    reopened = ChromaVectorStore(FakeEmbedder(), path=tmp_path)

    assert reopened.count() == 3


def test_reset_removes_old_chunks(chunks: list[Chunk]) -> None:
    """reset() empties the index, so a rebuild does not keep chunks from an old chunking."""
    store = new_store()
    store.add(chunks)

    store.reset()
    store.add(chunks[:1])

    assert store.count() == 1
