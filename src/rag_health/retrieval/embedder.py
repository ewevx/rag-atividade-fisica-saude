"""Embedding model wrapper (implements the Embedder contract)."""

# --- Libraries ---
from sentence_transformers import SentenceTransformer  # loads and runs embedding models

DEFAULT_MODEL = "intfloat/multilingual-e5-small"  # chosen in step 2.3 (see CLAUDE.md)


class E5Embedder:
    """Embeds texts with an E5 model.

    E5 models were trained with "query: " before questions and "passage: " before indexed
    texts; leaving the prefixes out lowers the quality of the search.
    """

    def __init__(self, model_name: str = DEFAULT_MODEL, device: str = "cpu") -> None:
        """Load the model (downloaded from Hugging Face on first use and cached afterwards)."""
        self._model = SentenceTransformer(model_name, device=device)

    @property
    def max_tokens(self) -> int:
        """Tokens the model reads; anything longer is silently cut."""
        return self._model.max_seq_length

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed texts that will be stored in the index."""
        return self._encode([f"passage: {text}" for text in texts])

    def embed_query(self, text: str) -> list[float]:
        """Embed one user question."""
        return self._encode([f"query: {text}"])[0]

    def _encode(self, texts: list[str]) -> list[list[float]]:
        """Run the model; normalized vectors make cosine similarity a plain dot product."""
        vectors = self._model.encode(texts, normalize_embeddings=True, batch_size=16)
        return vectors.tolist()
