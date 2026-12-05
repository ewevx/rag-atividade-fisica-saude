"""Domain data models: the vocabulary shared by every layer of the project.

No business logic and no PDF, database or LLM access lives here; only the shape of the data.
"""

# --- Libraries ---
from enum import Enum  # Enum: a fixed set of allowed values

from pydantic import BaseModel, Field, model_validator  # Pydantic: validates data on creation


class QuestionKind(str, Enum):
    """Kind of question, decided by the guardrail before retrieval and generation."""

    ANSWERABLE = "answerable"  # the answer may be in the guide: normal flow
    OUT_OF_SCOPE = "out_of_scope"  # outside the guide's topic: the system refuses
    CLINICAL_ADVICE = "clinical_advice"  # diagnosis, dose, treatment: refuse and redirect
    URGENT = "urgent"  # warning symptoms (e.g. chest pain): stop and seek care now
    PARTIAL = "partial"  # the guide does not answer it, but covers a closely related point


class ClinicalReason(str, Enum):
    """Why a question was refused as clinical advice (used in the message and in evaluation)."""

    MEDICATION = "medication"  # medicines, doses, supplements
    DIAGNOSIS = "diagnosis"  # interpreting a symptom ("what do I have?")
    TREATMENT = "treatment"  # treating or curing an injury or disease
    INDIVIDUAL_TRAINING = "individual_training"  # a personal workout plan, sets, loads
    URGENT_SYMPTOM = "urgent_symptom"  # warning symptom that needs care immediately


class GuardrailDecision(BaseModel):
    """What the guardrail decided about a question, before any search or LLM call."""

    kind: QuestionKind
    reason: ClinicalReason | None = None  # filled when the question is refused
    mentions_health_condition: bool = False  # e.g. asthma: answer, but add a health notice
    # Search phrases for the conditions named (e.g. ["asma"]): the guide's notes on a condition
    # sit in long "additional information" sections, so the service searches for them too
    condition_queries: list[str] = Field(default_factory=list)


class PageText(BaseModel):
    """Raw text of one PDF page."""

    number: int = Field(ge=1)  # PDF page number (starts at 1); ge=1 rejects 0 and negatives
    text: str  # extracted text, not cleaned yet


def format_page_range(page_start: int, page_end: int) -> str:
    """Return "12" for a single page or "12-13" for a range (used when citing sources)."""
    return str(page_start) if page_start == page_end else f"{page_start}-{page_end}"


class Chunk(BaseModel):
    """A piece of a document that is indexed and searched."""

    text: str  # content of the piece
    document: str  # name of the source document
    chapter: str  # chapter the piece belongs to
    section: str  # section (heading) the piece belongs to
    page_start: int = Field(ge=1)  # first PDF page the text comes from
    page_end: int = Field(ge=1)  # last PDF page of the text (same as page_start if one page)

    @model_validator(mode="after")
    def _check_page_order(self) -> "Chunk":
        """Reject chunks whose last page comes before the first page."""
        if self.page_end < self.page_start:
            raise ValueError("page_end must be >= page_start")
        return self

    @property
    def contextual_text(self) -> str:
        """Text to embed: chapter and section first, so identical sentences in different
        chapters (e.g. adults vs. people with disabilities) do not look the same to the search."""
        return f"{self.chapter} - {self.section}\n{self.text}"

    @property
    def pages(self) -> str:
        """Page label used in citations, e.g. "12" or "12-13"."""
        return format_page_range(self.page_start, self.page_end)


class RetrievedChunk(BaseModel):
    """A chunk returned by a search, together with its similarity score."""

    chunk: Chunk
    score: float  # the higher the score, the closer the chunk is to the question


class Citation(BaseModel):
    """Source cited in an answer: document and page range."""

    document: str
    page_start: int = Field(ge=1)
    page_end: int = Field(ge=1)

    @property
    def pages(self) -> str:
        """Page label, e.g. "12" or "12-13"."""
        return format_page_range(self.page_start, self.page_end)


class Answer(BaseModel):
    """Final answer delivered to the user."""

    text: str  # answer text (or refusal text)
    citations: list[Citation] = Field(default_factory=list)  # each object gets its own empty list
    refused: bool = False  # True when the system refused to answer
    kind: QuestionKind = QuestionKind.ANSWERABLE  # kind assigned by the guardrail
    reason: ClinicalReason | None = None  # why it was refused as clinical advice, if it was


class RagResult(BaseModel):
    """Everything the service produced for one question: the answer plus what led to it.

    The API shows only `answer`; the evaluation also looks at `retrieved` and `context`.
    """

    answer: Answer
    decision: GuardrailDecision  # what the guardrail decided before the search
    retrieved: list[RetrievedChunk] = Field(default_factory=list)  # raw search results
    context: list[RetrievedChunk] = Field(default_factory=list)  # passages given to the LLM
    evidence: list[str] = Field(default_factory=list)  # numbered texts the answer may cite (judge)
