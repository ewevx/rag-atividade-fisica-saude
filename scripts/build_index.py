"""Build the vector index of the guide from scratch and optionally run a test search.

Uses the same settings as the API (Settings.from_env reads .env), so the index is written where
the API will look for it and with the same embedding model.

Run from the project root:
    python scripts/build_index.py                     # rebuild the index
    python scripts/build_index.py "pergunta de teste" # rebuild and then search
"""

# --- Libraries ---
import sys
import time
from pathlib import Path

# --- Project code ---
from rag_health.config import Settings
from rag_health.ingestion.pipeline import build_guide_chunks
from rag_health.retrieval.chroma_store import ChromaVectorStore
from rag_health.retrieval.embedder import E5Embedder

ROOT = Path(__file__).parents[1]
GUIDE_PDF = ROOT / "data" / "guia.pdf"
TEST_TOP_K = 3  # passages shown for the optional test search


def main(question: str | None) -> None:
    """Chunk the guide, replace the index content and optionally search for one question."""
    if not GUIDE_PDF.exists():
        sys.exit(f"{GUIDE_PDF} not found: run scripts/download_data.py first")

    settings = Settings.from_env()
    chunks = build_guide_chunks(GUIDE_PDF, settings.chunk_max_chars)
    store = ChromaVectorStore(E5Embedder(settings.embedding_model), path=settings.index_dir)

    start = time.perf_counter()
    store.reset()  # old chunks from a previous chunking must not stay in the index
    store.add(chunks)
    print(f"{len(chunks)} chunks indexed in {settings.index_dir} "
          f"({time.perf_counter() - start:.1f}s, model {settings.embedding_model})")

    if question:
        print(f"\nQuestion: {question}")
        for position, hit in enumerate(store.search(question, top_k=TEST_TOP_K), start=1):
            chunk = hit.chunk
            print(f"{position}. score={hit.score:.3f} | {chunk.chapter} | {chunk.section} "
                  f"| p. {chunk.pages}\n   {chunk.text[:160]}...")


if __name__ == "__main__":
    # Everything after the script name is treated as the test question
    main(" ".join(sys.argv[1:]) or None)
