"""Composition root: the only place that knows the concrete classes and wires them together."""

# --- Project code ---
from rag_health.config import Settings
from rag_health.generation.generator import LlmGenerator
from rag_health.generation.groq_client import GroqChatClient
from rag_health.guardrails.rules import RuleBasedGuardrail
from rag_health.ingestion.guide_config import GUIDE_AUDIENCES, GUIDE_GENERAL_CHAPTERS
from rag_health.retrieval.audience import AudienceFilter
from rag_health.retrieval.chroma_store import ChromaVectorStore
from rag_health.retrieval.embedder import E5Embedder
from rag_health.retrieval.retriever import VectorRetriever
from rag_health.services.rag_service import RagService


def build_rag_service(settings: Settings) -> RagService:
    """Create the production RagService (ChromaDB + E5 + Groq) from the settings."""
    store = ChromaVectorStore(E5Embedder(settings.embedding_model), path=settings.index_dir)
    if store.count() == 0:
        raise RuntimeError(
            f"Empty index at {settings.index_dir}: run scripts/build_index.py first"
        )
    return RagService(
        guardrail=RuleBasedGuardrail(),
        retriever=VectorRetriever(store, top_k=settings.retrieve_k),
        generator=LlmGenerator(GroqChatClient(settings.groq_api_key, model=settings.llm_model)),
        audience_filter=AudienceFilter(GUIDE_AUDIENCES, GUIDE_GENERAL_CHAPTERS),
        relevance_threshold=settings.relevance_threshold,
        related_floor=settings.related_floor,
        context_size=settings.context_k,
    )
