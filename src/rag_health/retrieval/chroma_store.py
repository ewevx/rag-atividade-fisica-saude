"""Vector store backed by ChromaDB (implements the VectorStore contract)."""

# --- Libraries ---
import hashlib  # hashlib: builds stable ids from the chunk content
from pathlib import Path

import chromadb  # ChromaDB: local vector database

# --- Project code ---
from rag_health.domain.models import Chunk, RetrievedChunk
from rag_health.domain.protocols import Embedder

DEFAULT_COLLECTION = "guia_atividade_fisica"


class ChromaVectorStore:
    """Stores chunks in a ChromaDB collection and searches them by cosine similarity.

    The embedder is received from outside (dependency injection), so tests can use a fake one
    and the model can change without touching this class.
    """

    def __init__(
        self,
        embedder: Embedder,
        path: Path | None = None,
        collection_name: str = DEFAULT_COLLECTION,
    ) -> None:
        """Open (or create) the collection.

        path=None keeps everything in memory. Note: Chroma shares the in-memory client across
        the whole process, so two in-memory stores with the same collection_name see the same
        data; use different names (as the tests do) or a path.
        """
        self._embedder = embedder
        self._collection_name = collection_name
        self._client = (
            chromadb.PersistentClient(path=str(path)) if path else chromadb.EphemeralClient()
        )
        self._collection = self._open_collection()

    def _open_collection(self):  # returns a chromadb Collection
        """Open or create the collection; "cosine" makes distance = 1 - cosine similarity."""
        return self._client.get_or_create_collection(
            self._collection_name, metadata={"hnsw:space": "cosine"}
        )

    def reset(self) -> None:
        """Delete every stored chunk (used before rebuilding the index from scratch)."""
        self._client.delete_collection(self._collection_name)
        self._collection = self._open_collection()

    def count(self) -> int:
        """Number of chunks currently stored."""
        return self._collection.count()

    def add(self, chunks: list[Chunk]) -> None:
        """Store chunks; adding the same chunk twice replaces it instead of duplicating it."""
        if not chunks:
            return
        self._collection.upsert(
            ids=[self._chunk_id(chunk) for chunk in chunks],
            # The vector is built from the contextual text (chapter + section + text) ...
            embeddings=self._embedder.embed_documents([c.contextual_text for c in chunks]),
            # ... while the stored document is the plain text shown to the LLM and the user
            documents=[chunk.text for chunk in chunks],
            metadatas=[self._to_metadata(chunk) for chunk in chunks],
        )

    def search(self, query: str, top_k: int) -> list[RetrievedChunk]:
        """Return the top_k chunks most similar to the query, best first."""
        if top_k < 1:
            raise ValueError("top_k must be >= 1")
        if self.count() == 0:
            return []  # empty index: nothing to find
        result = self._collection.query(
            query_embeddings=[self._embedder.embed_query(query)],
            n_results=min(top_k, self.count()),
            include=["documents", "metadatas", "distances"],
        )
        # Chroma answers one list per query; only one query was sent, hence the [0]
        return [
            RetrievedChunk(chunk=self._from_record(text, meta), score=1.0 - distance)
            for text, meta, distance in zip(
                result["documents"][0], result["metadatas"][0], result["distances"][0]
            )
        ]

    @staticmethod
    def _chunk_id(chunk: Chunk) -> str:
        """Stable id: the same chunk always gets the same id, so re-indexing is idempotent."""
        key = f"{chunk.document}|{chunk.page_start}|{chunk.page_end}|{chunk.text}"
        return hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]

    @staticmethod
    def _to_metadata(chunk: Chunk) -> dict[str, str | int]:
        """Fields stored next to the vector (Chroma metadata only accepts flat values)."""
        return {
            "document": chunk.document,
            "chapter": chunk.chapter,
            "section": chunk.section,
            "page_start": chunk.page_start,
            "page_end": chunk.page_end,
        }

    @staticmethod
    def _from_record(text: str, meta: dict) -> Chunk:
        """Rebuild a Chunk from what Chroma returns."""
        return Chunk(
            text=text,
            document=str(meta["document"]),
            chapter=str(meta["chapter"]),
            section=str(meta["section"]),
            page_start=int(meta["page_start"]),
            page_end=int(meta["page_end"]),
        )
