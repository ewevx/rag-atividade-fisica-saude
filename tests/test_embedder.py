"""Tests for E5Embedder with a fake model (the real one is not downloaded in tests)."""

# --- Libraries ---
import numpy as np  # numpy: the fake model returns arrays, like the real one
import pytest

# --- Project code ---
from rag_health.retrieval import embedder as embedder_module


class FakeSentenceTransformer:
    """Records what it was asked to encode and returns one small vector per text."""

    def __init__(self, model_name: str, device: str) -> None:
        """Keep the arguments so the test can check them."""
        self.model_name, self.device = model_name, device
        self.max_seq_length = 512
        self.seen: list[str] = []
        self.normalized = None

    def encode(self, texts, normalize_embeddings, batch_size):
        """Return [len(text), 1.0] for each text."""
        self.seen.extend(texts)
        self.normalized = normalize_embeddings
        return np.array([[float(len(t)), 1.0] for t in texts])


@pytest.fixture
def embedder(monkeypatch):
    """An E5Embedder whose model is the fake above."""
    monkeypatch.setattr(embedder_module, "SentenceTransformer", FakeSentenceTransformer)
    return embedder_module.E5Embedder("any-model")


def test_documents_get_passage_prefix(embedder) -> None:
    """Indexed texts go to the model with "passage: " and come back as lists."""
    vectors = embedder.embed_documents(["texto"])

    assert embedder._model.seen == ["passage: texto"]
    assert vectors == [[14.0, 1.0]]


def test_query_gets_query_prefix_and_vectors_are_normalized(embedder) -> None:
    """Questions go with "query: ", and the model is asked for normalized vectors."""
    vector = embedder.embed_query("pergunta")

    assert embedder._model.seen == ["query: pergunta"]
    assert vector == [15.0, 1.0]
    assert embedder._model.normalized is True


def test_max_tokens_comes_from_the_model(embedder) -> None:
    """max_tokens reports the model's limit (texts beyond it are cut)."""
    assert embedder.max_tokens == 512
