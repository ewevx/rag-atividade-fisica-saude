"""Request and response models of the HTTP API (the public contract of the service)."""

# --- Libraries ---
from pydantic import BaseModel, Field

# --- Project models ---
from rag_health.domain.models import Answer, QuestionKind

MAX_QUESTION_CHARS = 500  # longer inputs are rejected: they are not questions about the guide


class AskRequest(BaseModel):
    """Body of POST /ask."""

    question: str = Field(min_length=3, max_length=MAX_QUESTION_CHARS,
                          examples=["Quanto tempo de atividade física um idoso deve fazer?"])


class Source(BaseModel):
    """One cited source: document and PDF pages."""

    document: str
    pages: str  # "12" or "12-13", as shown in the answer
    page_start: int
    page_end: int


class AskResponse(BaseModel):
    """Body returned by POST /ask."""

    answer: str  # final text, including notices and the disclaimer
    refused: bool  # True when the system did not answer from the guide
    kind: QuestionKind  # answerable, partial, out_of_scope, clinical_advice or urgent
    sources: list[Source]  # empty when refused

    @classmethod
    def from_answer(cls, answer: Answer) -> "AskResponse":
        """Convert the domain Answer into the API response."""
        return cls(
            answer=answer.text,
            refused=answer.refused,
            kind=answer.kind,
            sources=[
                Source(document=c.document, pages=c.pages,
                       page_start=c.page_start, page_end=c.page_end)
                for c in answer.citations
            ],
        )


class HealthResponse(BaseModel):
    """Body returned by GET /health."""

    status: str
