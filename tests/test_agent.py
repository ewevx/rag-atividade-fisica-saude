"""Tests for AgentService with a scripted fake LLM and the real tools (no network)."""

# --- Libraries ---
import json

from rag_health.agent.agent_service import AgentService
from rag_health.agent.recommendations import RecommendationTable
from rag_health.agent.toolbox import Toolbox
from rag_health.domain.models import Chunk, QuestionKind, RetrievedChunk
from rag_health.guardrails import messages
from rag_health.guardrails.rules import RuleBasedGuardrail

# --- Project code ---
from rag_health.ingestion.guide_config import (
    GUIDE_AUDIENCES,
    GUIDE_DOCUMENT,
    GUIDE_GENERAL_CHAPTERS,
)
from rag_health.retrieval.audience import AudienceFilter

TABLE = RecommendationTable()
WEEK = {"idade": 40, "atividades": [
    {"minutos": 30, "vezes_por_semana": 3, "intensidade": "moderada"},
    {"minutos": 20, "vezes_por_semana": 2, "intensidade": "vigorosa"}]}


class ScriptedClient:
    """Fake LLM: returns the scripted replies in order and records what it was sent."""

    def __init__(self, replies: list[dict]) -> None:
        self.replies = list(replies)
        self.calls: list[list[dict]] = []

    def complete_with_tools(self, messages: list[dict], tools: list[dict]) -> dict:
        self.calls.append([dict(m) for m in messages])
        return self.replies.pop(0)


class FakeRetriever:
    """Returns fixed passages and records the queries it received."""

    def __init__(self, hits: list[RetrievedChunk]) -> None:
        self.hits = hits
        self.queries: list[str] = []

    def retrieve(self, question: str) -> list[RetrievedChunk]:
        self.queries.append(question)
        return self.hits


def tool_call(name: str, args: dict, call_id: str = "c1") -> dict:
    """An assistant reply that calls one tool."""
    return {"content": None, "tool_calls": [
        {"id": call_id, "type": "function",
         "function": {"name": name, "arguments": json.dumps(args)}}]}


def final(text: str) -> dict:
    """An assistant reply with the final text."""
    return {"content": text, "tool_calls": None}


def make_agent(replies: list[dict], hits: list[RetrievedChunk] | None = None):
    """Agent with the real guardrail, table and filter, a fake search and a scripted LLM."""
    client = ScriptedClient(replies)
    audience = AudienceFilter(GUIDE_AUDIENCES, GUIDE_GENERAL_CHAPTERS)

    def new_toolbox() -> Toolbox:
        return Toolbox(TABLE, FakeRetriever(hits or []), audience, 0.865, 0.80)

    return AgentService(RuleBasedGuardrail(), client, new_toolbox, max_steps=3), client


def test_weekly_sum_answer_is_cited_and_carries_the_approximation_notice() -> None:
    """Tool result [1] becomes "(p. ...)", and the 1:2 notice is added by code."""
    agent, client = make_agent([
        tool_call("somar_semana", WEEK),
        final("Segundo o Guia de Atividade Física para a População Brasileira, a referência é "
              "150 minutos e você relatou o equivalente a 170 [1]."),
    ])

    result = agent.ask("Tenho 40 anos, caminho 30 min 3x e corro 20 min 2x. Estou dentro?")
    text = result.answer.text

    assert not result.answer.refused and result.answer.kind == QuestionKind.ANSWERABLE
    assert "(p. 24-25, 27)" in text
    assert "aproximação" in text and text.endswith(messages.DISCLAIMER)
    assert "Fonte: Guia de Atividade Física" in text
    tool_message = client.calls[1][-1]
    assert tool_message["role"] == "tool" and tool_message["content"].startswith("[1]")


def test_answer_without_citation_gets_one_repair_round() -> None:
    """A final answer with no [n] is sent back once; if it is cited then, it is accepted."""
    agent, client = make_agent([tool_call("classificar_intensidade", {"esforco": 6}),
                                final("Isso é moderado."),
                                final("Segundo o Guia de Atividade Física para a População "
                                      "Brasileira, esforço 6 é moderado [1].")])

    answer = agent.ask("Meu esforço foi 6, é moderado?").answer

    assert not answer.refused and "(p. 9)" in answer.text
    assert len(client.calls) == 3


def test_answer_still_without_citation_is_refused() -> None:
    """Rule 1 holds for the agent: no [n] even after the repair round means refusal."""
    agent, _ = make_agent([tool_call("classificar_intensidade", {"esforco": 6}),
                           final("Isso é moderado."), final("É moderado, sim.")])

    answer = agent.ask("Meu esforço foi 6, é moderado?").answer

    assert answer.refused and answer.kind == QuestionKind.OUT_OF_SCOPE


def test_guardrail_runs_before_the_llm() -> None:
    """Clinical and urgent questions are refused without calling the LLM."""
    agent, client = make_agent([])

    assert agent.ask("Senti dor no peito correndo").answer.kind == QuestionKind.URGENT
    assert agent.ask("Monte um treino para mim").answer.kind == QuestionKind.CLINICAL_ADVICE
    assert client.calls == []


def test_search_results_are_numbered_per_passage_and_recorded() -> None:
    """Each passage from buscar_no_guia is its own source; retrieved passages are kept."""
    passage = Chunk(text="Comportamento sedentário é...", document=GUIDE_DOCUMENT,
                    chapter="Capítulo 1 - Entendendo", section="S", page_start=10, page_end=10)
    hits = [RetrievedChunk(chunk=passage, score=0.9)]
    agent, _ = make_agent([tool_call("buscar_no_guia", {"consulta": "sedentário"}),
                           final("Segundo o Guia de Atividade Física para a População "
                                 "Brasileira, é o tempo sentado [1].")], hits)

    result = agent.ask("O que é comportamento sedentário?")

    assert "(p. 10)" in result.answer.text and result.retrieved == hits


def test_no_relevant_passage_and_no_answer_token_refuse() -> None:
    """An empty search and SEM_RESPOSTA end in the standard refusal."""
    agent, _ = make_agent([tool_call("buscar_no_guia", {"consulta": "passaporte"}),
                           final("SEM_RESPOSTA")])

    assert agent.ask("Como renovar o passaporte?").answer.refused


def test_loop_stops_after_max_steps() -> None:
    """If the model keeps calling tools, the agent stops and refuses."""
    agent, client = make_agent([tool_call("classificar_intensidade", {"esforco": 5})] * 3)

    assert agent.ask("Esforço 5?").answer.refused
    assert len(client.calls) == 3


def test_bad_tool_arguments_do_not_crash() -> None:
    """Unknown tools or broken JSON become failed results the model can read."""
    table_box = Toolbox(TABLE, FakeRetriever([]),
                        AudienceFilter(GUIDE_AUDIENCES, GUIDE_GENERAL_CHAPTERS), 0.865, 0.80)

    assert table_box.run("nao_existe", "{}")[0].ok is False
    assert table_box.run("somar_semana", "{quebrado")[0].ok is False


def test_neighbouring_citations_are_merged() -> None:
    """"[1][2][2]" on the same pages becomes a single "(p. ...)" group."""
    agent, _ = make_agent([tool_call("classificar_intensidade", {"esforco": 5}),
                           tool_call("classificar_intensidade", {"esforco": 7}, "c2"),
                           final("Segundo o Guia de Atividade Física para a População "
                                 "Brasileira, 5 é moderado e 7 é vigoroso [1][2][2].")])

    assert "(p. 9)." in agent.ask("Esforço 5 e 7?").answer.text


def test_search_tool_sends_the_query_without_the_guide_name() -> None:
    """The model's query reaches the retriever without the guide's name (step 7.4)."""
    retriever = FakeRetriever([])
    box = Toolbox(TABLE, retriever, AudienceFilter(GUIDE_AUDIENCES, GUIDE_GENERAL_CHAPTERS),
                  0.865, 0.80)

    box.run("buscar_no_guia", {"consulta": "força dias na semana segundo o Guia de Atividade "
                                           "Física para a População Brasileira"})

    assert retriever.queries == ["força dias na semana"]
