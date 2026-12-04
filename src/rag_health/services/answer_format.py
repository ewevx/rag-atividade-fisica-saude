"""Final formatting shared by the RAG service and the agent (business rule 4).

Every answer gets, in this order: the answer text, the tool notices (if any), the full source
line, the health-condition notice when needed and, always, the disclaimer. Refusals get only the
disclaimer. Keeping it in one place guarantees both flows format answers the same way.
"""

# --- Project code ---
from rag_health.domain.models import (
    Answer,
    GuardrailDecision,
    QuestionKind,
    RagResult,
    RetrievedChunk,
)
from rag_health.guardrails import messages


def join_blocks(*parts: str) -> str:
    """Join text blocks with a blank line between them, skipping empty ones."""
    return "\n\n".join(part.strip() for part in parts if part and part.strip())


def refusal_result(
    text: str,
    decision: GuardrailDecision,
    kind: QuestionKind | None = None,
    retrieved: list[RetrievedChunk] | None = None,
) -> RagResult:
    """A refusal: the message plus the disclaimer, no sources."""
    answer = Answer(
        text=join_blocks(text, messages.DISCLAIMER),
        refused=True,
        kind=kind or decision.kind,
        reason=decision.reason,
    )
    return RagResult(answer=answer, decision=decision, retrieved=retrieved or [])


def guardrail_refusal(decision: GuardrailDecision) -> RagResult | None:
    """The refusal decided before any search (urgent or clinical), or None to go on."""
    if decision.kind == QuestionKind.URGENT:
        return refusal_result(messages.URGENT, decision)
    if decision.kind == QuestionKind.CLINICAL_ADVICE and decision.reason is not None:
        return refusal_result(messages.clinical_refusal(decision.reason), decision)
    return None


def with_notices(
    answer: Answer, decision: GuardrailDecision, extra: list[str] | None = None,
) -> Answer:
    """Append tool notices, the source line, the health notice and the disclaimer."""
    blocks = [answer.text]
    if not answer.refused:
        blocks += list(dict.fromkeys(extra or []))  # tool notices, once each
        blocks.append(messages.source_line(answer.citations))
        if decision.mentions_health_condition:
            blocks.append(messages.HEALTH_CONDITION_NOTICE)
    blocks.append(messages.DISCLAIMER)
    return answer.model_copy(update={"text": join_blocks(*blocks)})
