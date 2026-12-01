"""Retriever: asks the vector store for the passages closest to a question (Retriever contract)."""

# --- Project code ---
from rag_health.domain.models import RetrievedChunk
from rag_health.domain.protocols import VectorStore

DEFAULT_TOP_K = 4  # passages handed to the generator (small corpus: 132 chunks)


class VectorRetriever:
    """Returns the top_k passages for a question, optionally dropping those below min_score.

    min_score=None keeps every passage; whether a score cut-off is useful is measured in
    eval/score_separation.py before it is switched on.
    """

    def __init__(
        self, store: VectorStore, top_k: int = DEFAULT_TOP_K, min_score: float | None = None
    ) -> None:
        """Configure how many passages to return and the optional minimum score."""
        if top_k < 1:
            raise ValueError("top_k must be >= 1")
        if min_score is not None and not -1.0 <= min_score <= 1.0:
            raise ValueError("min_score must be between -1 and 1 (cosine similarity)")
        self._store = store
        self._top_k = top_k
        self._min_score = min_score

    def retrieve(self, question: str) -> list[RetrievedChunk]:
        """Return the passages for `question`, best first; empty for a blank question."""
        if not question.strip():
            return []  # nothing to search for
        hits = self._store.search(question, top_k=self._top_k)
        if self._min_score is None:
            return hits
        return [hit for hit in hits if hit.score >= self._min_score]
