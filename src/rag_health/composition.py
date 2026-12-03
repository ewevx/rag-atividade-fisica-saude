"""Composition root: the only place that knows the concrete classes and wires them together."""

# --- Project code ---
from rag_health.agent.agent_service import AgentService
from rag_health.agent.recommendations import RecommendationTable
from rag_health.agent.toolbox import Toolbox
from rag_health.config import Settings
from rag_health.domain.protocols import QuestionAnswerer
from rag_health.generation.generator import LlmGenerator
from rag_health.generation.groq_client import GroqChatClient
from rag_health.guardrails.rules import RuleBasedGuardrail
from rag_health.ingestion.guide_config import GUIDE_AUDIENCES, GUIDE_GENERAL_CHAPTERS
from rag_health.retrieval.audience import AudienceFilter
from rag_health.retrieval.chroma_store import ChromaVectorStore
from rag_health.retrieval.embedder import E5Embedder
from rag_health.retrieval.retriever import VectorRetriever
from rag_health.services.rag_service import RagService


def build_answerer(settings: Settings) -> QuestionAnswerer:
    """The service the API uses: the agent when USE_AGENT is on, else the fixed RAG."""
    return build_agent_service(settings) if settings.use_agent else build_rag_service(settings)


def build_agent_service(settings: Settings, client: GroqChatClient | None = None) -> AgentService:
    """Create the agent (tool calling over Groq) with the same retrieval and limits as the RAG.

    client: an existing Groq client to reuse (the evaluation passes one to read its token count).
    """
    store = _open_store(settings)
    retriever = VectorRetriever(store, top_k=settings.retrieve_k)
    audience_filter = AudienceFilter(GUIDE_AUDIENCES, GUIDE_GENERAL_CHAPTERS)
    table = RecommendationTable()

    def new_toolbox() -> Toolbox:
        """A fresh toolbox per question (it records the passages it retrieved)."""
        return Toolbox(table, retriever, audience_filter,
                       settings.relevance_threshold, settings.related_floor)

    return AgentService(
        guardrail=RuleBasedGuardrail(),
        client=client or _new_client(settings),
        toolbox_factory=new_toolbox,
        max_steps=settings.agent_max_steps,
    )


def _new_client(settings: Settings) -> GroqChatClient:
    """The Groq client for answers, with the configured model."""
    return GroqChatClient(settings.groq_api_key, model=settings.llm_model)


def _open_store(settings: Settings) -> ChromaVectorStore:
    """Open the vector index; fail clearly if it was never built."""
    store = ChromaVectorStore(E5Embedder(settings.embedding_model), path=settings.index_dir)
    if store.count() == 0:
        raise RuntimeError(
            f"Empty index at {settings.index_dir}: run scripts/build_index.py first"
        )
    return store


def build_rag_service(settings: Settings, client: GroqChatClient | None = None) -> RagService:
    """Create the production RagService (ChromaDB + E5 + Groq) from the settings.

    client: an existing Groq client to reuse (the evaluation passes one to read its token count).
    """
    store = _open_store(settings)
    return RagService(
        guardrail=RuleBasedGuardrail(),
        retriever=VectorRetriever(store, top_k=settings.retrieve_k),
        generator=LlmGenerator(client or _new_client(settings)),
        audience_filter=AudienceFilter(GUIDE_AUDIENCES, GUIDE_GENERAL_CHAPTERS),
        relevance_threshold=settings.relevance_threshold,
        related_floor=settings.related_floor,
        context_size=settings.context_k,
    )
