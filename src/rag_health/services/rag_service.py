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
from rag_health.domain.models import QuestionKind, RagResult
from rag_health.domain.protocols import Generator, Guardrail, PassageFilter, Retriever
from rag_health.guardrails import messages
from rag_health.services.answer_format import guardrail_refusal, refusal_result, with_notices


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
        self._guardrail = guardrail
        self._retriever = retriever
        self._generator = generator
        self._audience_filter = audience_filter
        self._threshold = relevance_threshold
        self._floor = related_floor
        self._context_size = context_size

    def ask(self, question: str) -> RagResult:
        """Run the whole flow for one question."""
        decision = self._guardrail.classify(question)

        # 1. Refusals decided before the search
        refusal = guardrail_refusal(decision)
        if refusal is not None:
            return refusal

        # 2. Retrieval and relevance threshold (first passage is the best one)
        retrieved = self._retriever.retrieve(question)
        if not retrieved or retrieved[0].score < self._floor:
            return refusal_result(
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

        # 5. Notices: source line, health notice and disclaimer (answer_format.py)
        answer = with_notices(answer, decision)
        evidence = [f"[{n}] {hit.chunk.chapter} | páginas {hit.chunk.pages}\n{hit.chunk.text}"
                    for n, hit in enumerate(context, start=1)]
        return RagResult(answer=answer, decision=decision, retrieved=retrieved, context=context,
                         evidence=evidence)
