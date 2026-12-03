"""Contracts (Protocols) between layers.

A Protocol describes WHAT a component must be able to do, not HOW it does it.
Services depend on these contracts instead of concrete classes (Chroma, Groq, pypdf),
so an implementation can be swapped and tests can use fakes.
"""

# --- Libraries ---
from pathlib import Path  # Path: file paths handled safely
from typing import Protocol  # Protocol: base class used to declare contracts

# --- Project models ---
from rag_health.domain.models import (
    Answer,
    Chunk,
    GuardrailDecision,
    PageText,
    RagResult,
    RetrievedChunk,
)


class DocumentLoader(Protocol):
    """Reads a document and returns its text page by page."""

    def load(self, path: Path) -> list[PageText]: ...


class Embedder(Protocol):
    """Turns text into vectors (lists of numbers) that capture its meaning."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...  # texts to be indexed

    def embed_query(self, text: str) -> list[float]: ...  # a user question


class VectorStore(Protocol):
    """Stores chunks and finds the ones closest to a question."""

    def add(self, chunks: list[Chunk]) -> None: ...  # writes the chunks into the index

    def search(self, query: str, top_k: int) -> list[RetrievedChunk]: ...  # top_k = how many to return


class Retriever(Protocol):
    """Given a question, returns the most relevant passages."""

    def retrieve(self, question: str) -> list[RetrievedChunk]: ...


class Guardrail(Protocol):
    """Decides, before the search, whether a question may be answered or must be refused."""

    def classify(self, question: str) -> GuardrailDecision: ...


class PassageFilter(Protocol):
    """Removes passages that do not fit the question (e.g. another audience's chapter)."""

    def apply(self, question: str, hits: list[RetrievedChunk]) -> list[RetrievedChunk]: ...


class ChatClient(Protocol):
    """Sends a chat conversation to an LLM and returns the text of its reply."""

    def complete(self, messages: list[dict[str, str]]) -> str: ...  # messages: role + content


class ToolChatClient(Protocol):
    """LLM that may answer with tool calls (OpenAI-style messages and tool specs)."""

    def complete_with_tools(
        self, messages: list[dict], tools: list[dict]
    ) -> dict: ...  # assistant message: {"content": str | None, "tool_calls": [...] | None}


class QuestionAnswerer(Protocol):
    """Anything the API can ask: the fixed RAG pipeline or the agent."""

    def ask(self, question: str) -> RagResult: ...


class Generator(Protocol):
    """Writes the answer from the question and the retrieved passages, with citations."""

    def generate(
        self,
        question: str,
        context: list[RetrievedChunk],
        health_condition: bool = False,  # the question mentions a personal health condition
        weak_match: bool = False,  # best passage below the threshold: may not answer
    ) -> Answer: ...
