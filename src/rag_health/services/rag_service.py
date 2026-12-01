"""RagService: the question-answering flow, from the question to the final answer.

Flow (business rules in CLAUDE.md):
1. Guardrail, before any search: urgent symptom or clinical advice -> refusal, no LLM call.
2. Retrieval: best passage below the related floor -> out-of-scope refusal, no LLM call;
   between the floor and the relevance threshold -> "weak match": the generator is warned that
   the passages may not answer (it answers only if a passage does, otherwise gives a partial
   answer "the guide does not answer this, but says..." or refuses).
3. Audience filter: keep the passages of the audience the question is about.
4. Generator: answer with citations (or refusal when the passages do not answer).
5. Notices: full source reference, health-condition notice when needed and, always, the
   disclaimer (it says the answer does not replace a doctor's evaluation).

The service only knows the contracts (Guardrail, Retriever, PassageFilter, Generator); the
concrete classes are
chosen in composition.py.
"""

# --- Project code ---
from rag_health.domain.models import (
    Answer,
    GuardrailDecision,
    QuestionKind,
    RagResult,
    RetrievedChunk,
)
from rag_health.domain.protocols import Generator, Guardrail, PassageFilter, Retriever
from rag_health.guardrails import messages


class RagService:
    """Answers questions about the guide following the project's business rules."""

    def __init__(
        self,
        guardrail: Guardrail,
        retriever: Retriever,
        generator: Generator,
        audience_filter: PassageFilter,
        relevance_threshold: float,
        related_floor: float,
        context_size: int = 4,
    ) -> None:
        """relevance_threshold: minimum score of the best passage for a full answer (decision 10).
        related_floor: minimum score for a partial answer (below it: plain refusal).
        context_size: passages handed to the generator after the audience filter."""
        if context_size < 1:
            raise ValueError("context_size must be >= 1")
        if related_floor > relevance_threshold:
            raise ValueError("related_floor must be <= relevance_threshold")
        self._floor = related_floor
        self._guardrail = guardrail
        self._retriever = retriever
        self._generator = generator
        self._audience_filter = audience_filter
        self._threshold = relevance_threshold
        self._context_size = context_size

    def ask(self, question: str) -> RagResult:
        """Run the whole flow for one question."""
        decision = self._guardrail.classify(question)

        # 1. Refusals decided before the search
        if decision.kind == QuestionKind.URGENT:
            return self._refusal(messages.URGENT, decision)
        if decision.kind == QuestionKind.CLINICAL_ADVICE and decision.reason is not None:
            return self._refusal(messages.clinical_refusal(decision.reason), decision)

        # 2. Retrieval and relevance threshold (first passage is the best one)
        retrieved = self._retriever.retrieve(question)
        if not retrieved or retrieved[0].score < self._floor:
            return self._refusal(
                messages.OUT_OF_SCOPE, decision, kind=QuestionKind.OUT_OF_SCOPE, retrieved=retrieved
            )
        weak_match = retrieved[0].score < self._threshold

        # 3. Audience filter, then keep the best passages
        context = self._audience_filter.apply(question, retrieved)[: self._context_size]

        # 4. Generation
        answer = self._generator.generate(
            question,
            context,
            health_condition=decision.mentions_health_condition,
            weak_match=weak_match,
        )

        # 5. Notices (the refusal text from the generator only gets the disclaimer)
        notices = []
        if not answer.refused:
            notices.append(messages.source_line(answer.citations))  # full reference
        if not answer.refused and decision.mentions_health_condition:
            notices.append(messages.HEALTH_CONDITION_NOTICE)
        notices.append(messages.DISCLAIMER)
        answer = answer.model_copy(update={"text": _join(answer.text, *notices)})
        return RagResult(answer=answer, decision=decision, retrieved=retrieved, context=context)

    @staticmethod
    def _refusal(
        text: str,
        decision: GuardrailDecision,
        kind: QuestionKind | None = None,
        retrieved: list[RetrievedChunk] | None = None,
    ) -> RagResult:
        """Build a refusal result; the disclaimer is always appended."""
        answer = Answer(
            text=_join(text, messages.DISCLAIMER),
            refused=True,
            kind=kind or decision.kind,
            reason=decision.reason,
        )
        return RagResult(answer=answer, decision=decision, retrieved=retrieved or [])


def _join(*parts: str) -> str:
    """Join text blocks with a blank line between them."""
    return "\n\n".join(part.strip() for part in parts if part.strip())
