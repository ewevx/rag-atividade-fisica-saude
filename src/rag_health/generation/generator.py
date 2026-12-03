"""LLM generator: builds the prompt, calls the model and turns [n] markers into citations.

Implements the Generator contract. Business rule 1 is enforced here too: an answer without at
least one valid citation is treated as a refusal, never shown as if it came from the guide.
"""

# --- Libraries ---
import re  # re: finds the [n] citation markers

# --- Project code ---
from rag_health.domain.models import Answer, Citation, QuestionKind, RetrievedChunk
from rag_health.domain.protocols import ChatClient
from rag_health.generation.prompt import NO_ANSWER_TOKEN, PARTIAL_TOKEN, build_messages
from rag_health.guardrails.messages import ATTRIBUTION, OUT_OF_SCOPE, PARTIAL_PREFIX

# "[1]", "[2, 3]" or "[1][2]" (the last form is two separate matches)
_MARKER = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
# A merged page group such as "(p. 12-13, 24, 24)"
_PAGE_GROUP = re.compile(r"\(p\. ([^)]*)\)")
# Unicode hyphens and spaces some models emit, replaced by plain characters
_ODD_CHARACTERS = str.maketrans({"‑": "-", "‐": "-", " ": " ", " ": " "})


class LlmGenerator:
    """Generates answers with an LLM, citing the guide pages of the passages it used."""

    def __init__(self, client: ChatClient) -> None:
        """Receive the chat client from outside (Groq in production, a fake in tests)."""
        self._client = client

    def generate(
        self,
        question: str,
        context: list[RetrievedChunk],
        health_condition: bool = False,
        weak_match: bool = False,
    ) -> Answer:
        """Return the answer with citations, a partial answer, or a refusal.

        health_condition=True: report what the guide says about the condition, no individual
        clearance. weak_match=True (best passage below the relevance threshold): the model is
        warned that the passages may not answer and that a partial answer or refusal is expected
        unless a passage answers directly; rule 1 (citation required) still applies.
        """
        if not context:
            return self._refusal()  # nothing to base an answer on: the LLM is not called

        messages = build_messages(question, context, health_condition, weak_match)
        reply = self._client.complete(messages).translate(_ODD_CHARACTERS).strip()
        if NO_ANSWER_TOKEN in reply:
            return self._refusal()

        is_partial = reply.upper().startswith(PARTIAL_TOKEN)
        if is_partial:
            reply = reply[len(PARTIAL_TOKEN):].strip()

        text, citations = self._resolve_citations(reply, context)
        if not citations:
            return self._refusal()  # rule 1: no citation, no answer
        if is_partial:
            return Answer(text=f"{PARTIAL_PREFIX} {text}", citations=citations,
                          kind=QuestionKind.PARTIAL)
        return Answer(text=ensure_attribution(text), citations=citations,
                      kind=QuestionKind.ANSWERABLE)

    @staticmethod
    def _resolve_citations(
        reply: str, context: list[RetrievedChunk]
    ) -> tuple[str, list[Citation]]:
        """Replace each [n] with "(p. X)" and collect the cited passages, in order, once each."""
        citations: list[Citation] = []

        def replace(match: re.Match[str]) -> str:
            """Turn one marker into page labels; unknown passage numbers are dropped."""
            labels = []
            for number in (int(n) for n in match.group(1).split(",")):
                if not 1 <= number <= len(context):
                    continue  # the model cited a passage that does not exist
                chunk = context[number - 1].chunk
                citation = Citation(
                    document=chunk.document, page_start=chunk.page_start, page_end=chunk.page_end
                )
                if citation not in citations:
                    citations.append(citation)
                if chunk.pages not in labels:
                    labels.append(chunk.pages)
            return f"(p. {', '.join(labels)})" if labels else ""

        return tidy_page_labels(_MARKER.sub(replace, reply)), citations

    @staticmethod
    def _refusal() -> Answer:
        """Standard refusal when the guide does not answer the question."""
        return Answer(text=OUT_OF_SCOPE, refused=True, kind=QuestionKind.OUT_OF_SCOPE)


def _dedupe_pages(match: re.Match[str]) -> str:
    """Remove repeated page labels inside one "(p. ...)" group, keeping their order."""
    labels = list(dict.fromkeys(label.strip() for label in match.group(1).split(",")))
    return f"(p. {', '.join(labels)})"


def ensure_attribution(text: str) -> str:
    """Make sure the answer opens by naming the guide, so it never reads like an opinion.

    The prompt asks for it; if the model forgot, the attribution is added here.
    """
    if text.lower().startswith(ATTRIBUTION.lower()):
        return text
    return f"{ATTRIBUTION}: {text}"


def tidy_page_labels(text: str) -> str:
    """Merge neighbouring "(p. X)" groups, drop repeated pages and stray spaces."""
    # "(p. 12) (p. 24)" -> "(p. 12, 24)"; only page groups merge, never "(30 min x 3) (p. 40)"
    merged = None
    while merged != text:  # repeat: each pass merges one neighbour per group
        merged, text = text, re.sub(r"(\(p\. [^)]*)\)\s*\(p\. ", r"\1, ", text)
    text = _PAGE_GROUP.sub(_dedupe_pages, text)  # "(p. 30, 30)" -> "(p. 30)"
    text = re.sub(r"[ \t]+([.,;:])", r"\1", text)  # no space before punctuation
    return re.sub(r"[ \t]{2,}", " ", text).strip()
