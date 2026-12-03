"""Tests for LlmGenerator and the prompt, with a fake chat client (step 3.3)."""

# --- Project code ---
from rag_health.domain.models import Chunk, QuestionKind, RetrievedChunk
from rag_health.generation.generator import LlmGenerator
from rag_health.generation.prompt import NO_ANSWER_TOKEN, build_messages
from rag_health.guardrails.messages import OUT_OF_SCOPE, PARTIAL_PREFIX


def passage(chapter: str, page_start: int, page_end: int, text: str = "Texto.") -> RetrievedChunk:
    """A retrieved passage with the given chapter and pages."""
    chunk = Chunk(text=text, document="Guia", chapter=chapter, section="Seção",
                  page_start=page_start, page_end=page_end)
    return RetrievedChunk(chunk=chunk, score=0.9)


CONTEXT = [
    passage("Capítulo 2", 12, 13, "Crianças de 3 a 5 anos: pelo menos 3 horas por dia."),
    passage("Capítulo 4", 24, 25, "Adultos: pelo menos 150 minutos por semana."),
]


class FakeClient:
    """Returns a fixed reply and keeps the messages it received."""

    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.messages: list[dict[str, str]] | None = None

    def complete(self, messages: list[dict[str, str]]) -> str:
        self.messages = messages
        return self.reply


def test_markers_become_page_citations() -> None:
    """[n] markers are replaced by pages and turned into citations, in order."""
    client = FakeClient("Segundo o Guia de Atividade Física para a População Brasileira, crianças de 3 a 5 anos precisam de 3 horas por dia [1]. Adultos, 150 minutos [2].")

    answer = LlmGenerator(client).generate("pergunta", CONTEXT)

    assert answer.text == "Segundo o Guia de Atividade Física para a População Brasileira, crianças de 3 a 5 anos precisam de 3 horas por dia (p. 12-13). Adultos, 150 minutos (p. 24-25)."
    assert [c.pages for c in answer.citations] == ["12-13", "24-25"]
    assert not answer.refused and answer.kind == QuestionKind.ANSWERABLE


def test_grouped_and_repeated_markers() -> None:
    """"[1, 2]" and repeated markers give one citation per passage."""
    answer = LlmGenerator(FakeClient("Segundo o Guia de Atividade Física para a População Brasileira, ambos [1, 2]. De novo [1].")).generate("p", CONTEXT)

    assert answer.text == "Segundo o Guia de Atividade Física para a População Brasileira, ambos (p. 12-13, 24-25). De novo (p. 12-13)."
    assert len(answer.citations) == 2


def test_no_answer_token_becomes_refusal() -> None:
    """When the model says the passages do not answer, the standard refusal is returned."""
    answer = LlmGenerator(FakeClient(NO_ANSWER_TOKEN)).generate("p", CONTEXT)

    assert answer.refused and answer.kind == QuestionKind.OUT_OF_SCOPE
    assert answer.text == OUT_OF_SCOPE and answer.citations == []


def test_answer_without_valid_citation_is_refused() -> None:
    """Rule 1: text with no citation, or only citations to missing passages, is refused."""
    assert LlmGenerator(FakeClient("Faça exercício todo dia.")).generate("p", CONTEXT).refused
    assert LlmGenerator(FakeClient("Faça exercício [7].")).generate("p", CONTEXT).refused


def test_empty_context_does_not_call_the_llm() -> None:
    """Without passages the generator refuses and never calls the model."""
    client = FakeClient("não deveria ser usado [1]")

    answer = LlmGenerator(client).generate("p", [])

    assert answer.refused and client.messages is None


def test_odd_hyphens_are_normalized() -> None:
    """Non-breaking hyphens emitted by the model become plain hyphens."""
    answer = LlmGenerator(FakeClient("Segundo o Guia de Atividade Física para a População Brasileira, bem\u2011estar [1].")).generate("p", CONTEXT)

    assert answer.text == "Segundo o Guia de Atividade Física para a População Brasileira, bem-estar (p. 12-13)."


def test_prompt_numbers_passages_with_chapter_and_pages() -> None:
    """The user message lists each passage with its number, chapter and pages."""
    messages = build_messages("Quanto tempo?", CONTEXT)

    assert messages[0]["role"] == "system" and NO_ANSWER_TOKEN in messages[0]["content"]
    assert "[1] Capítulo 2 | Seção | páginas 12-13" in messages[1]["content"]
    assert "[2] Capítulo 4 | Seção | páginas 24-25" in messages[1]["content"]
    assert messages[1]["content"].endswith("Pergunta: Quanto tempo?")


def test_health_condition_adds_rule_to_prompt() -> None:
    """With health_condition=True the system prompt forbids saying yes/no to the activity."""
    client = FakeClient("O guia orienta que [1].")

    LlmGenerator(client).generate("Tenho asma, posso nadar?", CONTEXT, health_condition=True)

    assert "Não dê liberação individual" in client.messages[0]["content"]


def test_same_page_from_two_passages_is_shown_once() -> None:
    """Two different passages on the same page give "(p. 30)", not "(p. 30, 30)"."""
    context = [passage("Capítulo 5", 30, 30, "A."), passage("Capítulo 5", 30, 30, "B.")]

    answer = LlmGenerator(FakeClient("Segundo o Guia de Atividade Física para a População Brasileira, texto [1][2].")).generate("p", context)

    assert answer.text == "Segundo o Guia de Atividade Física para a População Brasileira, texto (p. 30)."


def test_missing_attribution_is_added() -> None:
    """If the model forgets to name the guide, the attribution is added in front."""
    answer = LlmGenerator(FakeClient("Pelo menos 30 minutos por dia [1].")).generate("p", CONTEXT)

    assert answer.text == (
        "Segundo o Guia de Atividade Física para a População Brasileira: "
        "Pelo menos 30 minutos por dia (p. 12-13)."
    )


def test_partial_answer_gets_the_partial_opening() -> None:
    """A "PARCIAL:" reply becomes a PARTIAL answer that says the guide does not answer it."""
    reply = "PARCIAL: o guia sugere pausas para alongar o corpo quando se fica muito tempo sentado [2]."

    answer = LlmGenerator(FakeClient(reply)).generate("p", CONTEXT)

    assert answer.kind == QuestionKind.PARTIAL and not answer.refused
    assert answer.text.startswith(PARTIAL_PREFIX)
    assert answer.text.endswith("sentado (p. 24-25).")
    assert [c.pages for c in answer.citations] == ["24-25"]


def test_weak_match_still_accepts_a_cited_full_answer() -> None:
    """With a weak match, a full answer that cites a passage is accepted (rule 1 still applies)."""
    full = "Segundo o Guia de Atividade Física para a População Brasileira, 3 horas [1]."

    answer = LlmGenerator(FakeClient(full)).generate("p", CONTEXT, weak_match=True)

    assert answer.kind == QuestionKind.ANSWERABLE and not answer.refused


def test_weak_match_rule_is_added_to_the_prompt() -> None:
    """weak_match=True warns the model that the passages may not answer the question."""
    client = FakeClient("SEM_RESPOSTA")

    LlmGenerator(client).generate("p", CONTEXT, weak_match=True)

    assert "podem não responder" in client.messages[0]["content"].replace("\n", " ")


def test_only_page_groups_are_merged() -> None:
    """A parenthesis that is not a page label is never merged with the citation after it."""
    from rag_health.generation.generator import tidy_page_labels

    assert tidy_page_labels("90 min (30 min x 3) (p. 40).") == "90 min (30 min x 3) (p. 40)."
    assert tidy_page_labels("A (p. 12) (p. 24) (p. 12).") == "A (p. 12, 24)."
