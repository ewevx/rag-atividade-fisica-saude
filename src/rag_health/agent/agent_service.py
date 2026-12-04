"""Agent: the LLM chooses tools (search, recommendation, intensity, weekly sum), then answers.

Same contract and same rules as RagService (QuestionAnswerer):
1. the guardrail runs first; urgent and clinical questions never reach the LLM;
2. the LLM may call tools up to max_steps rounds; each tool result gets a number [n];
3. the final text must cite at least one result, or it becomes a refusal (rule 1);
4. tool notices (e.g. the "1 vigorous = 2 moderate" approximation), the source line, the health
   notice and the disclaimer are added by code, not left to the model.
"""

# --- Libraries ---
import json
import re

# --- Project code ---
from rag_health.agent.prompt import agent_system_prompt
from rag_health.agent.recommendations import ToolResult
from rag_health.agent.toolbox import Toolbox
from rag_health.domain.models import Answer, Citation, QuestionKind, RagResult
from rag_health.domain.protocols import Guardrail, ToolChatClient
from rag_health.generation.generator import ensure_attribution, tidy_page_labels
from rag_health.generation.prompt import NO_ANSWER_TOKEN
from rag_health.guardrails import messages
from rag_health.ingestion.guide_config import GUIDE_DOCUMENT
from rag_health.services.answer_format import guardrail_refusal, refusal_result, with_notices

DOCUMENT = GUIDE_DOCUMENT  # every tool result comes from the guide
_MARKER = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")  # "[1]" or "[1, 2]"
# Sent once when the final answer has no [n]: citation is mandatory (business rule 1)
CITE_AGAIN = ("Reescreva a mesma resposta citando, depois de cada informação, o número do "
              "resultado de onde ela veio, entre colchetes, como [1]. Não acrescente nada.")


class AgentService:
    """Answers questions with tool calling, following the project's business rules."""

    def __init__(
        self, guardrail: Guardrail, client: ToolChatClient, toolbox_factory, max_steps: int = 4,
    ) -> None:
        """toolbox_factory: a function that returns a fresh Toolbox for each question."""
        if max_steps < 1:
            raise ValueError("max_steps must be >= 1")
        self._guardrail = guardrail
        self._client = client
        self._new_toolbox = toolbox_factory
        self._max_steps = max_steps

    def ask(self, question: str) -> RagResult:
        """Run guardrail, tool loop and final formatting for one question."""
        decision = self._guardrail.classify(question)
        refusal = guardrail_refusal(decision)
        if refusal is not None:
            return refusal

        toolbox: Toolbox = self._new_toolbox()
        results: list[ToolResult] = []  # numbered sources: results[n - 1] is [n]
        conversation = [
            {"role": "system", "content": agent_system_prompt(decision.mentions_health_condition)},
            {"role": "user", "content": question},
        ]
        final_text = ""
        for _ in range(self._max_steps):
            reply = self._client.complete_with_tools(conversation, toolbox.specs)
            calls = reply.get("tool_calls") or []
            if not calls:
                final_text = (reply.get("content") or "").strip()
                break
            conversation.append({"role": "assistant", "content": reply.get("content") or "",
                                 "tool_calls": calls})
            for call in calls:
                function = call.get("function", {})
                outputs = toolbox.run(function.get("name", ""), function.get("arguments"))
                conversation.append({"role": "tool", "tool_call_id": call.get("id", ""),
                                     "content": self._register(outputs, results)})

        if not final_text or NO_ANSWER_TOKEN in final_text:
            return refusal_result(messages.OUT_OF_SCOPE, decision,
                                  kind=QuestionKind.OUT_OF_SCOPE, retrieved=toolbox.retrieved)

        text, cited = _resolve_citations(final_text, results)
        if not cited and results:
            # One repair round: the model answered from the tools but forgot the [n] markers
            conversation += [{"role": "assistant", "content": final_text},
                             {"role": "user", "content": CITE_AGAIN}]
            reply = self._client.complete_with_tools(conversation, [])
            retry = (reply.get("content") or "").strip()
            if NO_ANSWER_TOKEN not in retry:
                text, cited = _resolve_citations(retry, results)
        if not cited:
            return refusal_result(messages.OUT_OF_SCOPE, decision,  # rule 1: no citation
                                  kind=QuestionKind.OUT_OF_SCOPE, retrieved=toolbox.retrieved)

        spans = dict.fromkeys(span for r in cited for span in _ranges(r.pages))  # unique, in order
        citations = [Citation(document=DOCUMENT, page_start=a, page_end=b) for a, b in spans]
        notices = [notice for r in cited for notice in r.notices]
        answer = Answer(text=ensure_attribution(text), citations=citations,
                        kind=QuestionKind.ANSWERABLE)
        answer = with_notices(answer, decision, extra=notices)
        evidence = [f"[{n}] {r.text}\n(páginas {_label(r.pages)})"
                    for n, r in enumerate(results, 1)]
        return RagResult(answer=answer, decision=decision, retrieved=toolbox.retrieved,
                         evidence=evidence)

    @staticmethod
    def _register(outputs: list[ToolResult], results: list[ToolResult]) -> str:
        """Number successful results as sources and build the tool message for the LLM."""
        blocks = []
        for output in outputs:
            if not output.ok or not output.pages:
                blocks.append(output.text)  # informative only: cannot be cited
                continue
            results.append(output)
            blocks.append(f"[{len(results)}] {output.text}\n(fonte: {output.chapter}, páginas "
                          f"{_label(output.pages)})")
        return "\n\n".join(blocks) or json.dumps({"erro": "sem resultado"})


def _resolve_citations(text: str, results: list[ToolResult]) -> tuple[str, list[ToolResult]]:
    """Replace [n] with "(p. X)" and return the cited results in order, once each."""
    cited: list[ToolResult] = []

    def replace(match: re.Match[str]) -> str:
        """Turn one marker into page labels; unknown numbers are dropped."""
        labels = []
        for number in (int(n) for n in match.group(1).split(",")):
            if 1 <= number <= len(results):
                result = results[number - 1]
                if result not in cited:
                    cited.append(result)
                labels.append(_label(result.pages))
        return f"(p. {', '.join(dict.fromkeys(labels))})" if labels else ""

    return tidy_page_labels(_MARKER.sub(replace, text)), cited


def _ranges(pages: list[int]) -> list[tuple[int, int]]:
    """[24, 25, 27] -> [(24, 25), (27, 27)]."""
    spans: list[tuple[int, int]] = []
    for page in sorted(set(pages)):
        if spans and page == spans[-1][1] + 1:
            spans[-1] = (spans[-1][0], page)
        else:
            spans.append((page, page))
    return spans


def _label(pages: list[int]) -> str:
    """[24, 25, 27] -> "24-25, 27"."""
    return ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in _ranges(pages))
