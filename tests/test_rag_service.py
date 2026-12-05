"""Tests for RagService with fake retriever and generator (step 3.4)."""

# --- Project code ---
from rag_health.domain.models import Answer, Chunk, Citation, QuestionKind, RetrievedChunk
from rag_health.guardrails import messages
from rag_health.guardrails.rules import RuleBasedGuardrail
from rag_health.ingestion.guide_config import (
    GUIDE_AUDIENCES,
    GUIDE_DOCUMENT,
    GUIDE_GENERAL_CHAPTERS,
)
from rag_health.retrieval.audience import AudienceFilter
from rag_health.services.rag_service import RagService

THRESHOLD = 0.865
FLOOR = 0.80


def hit(chapter: str, page: int, score: float) -> RetrievedChunk:
    """A retrieved passage with chapter, page and score."""
    chunk = Chunk(text="Texto.", document=GUIDE_DOCUMENT, chapter=chapter, section="Seção",
                  page_start=page, page_end=page)
    return RetrievedChunk(chunk=chunk, score=score)


class FakeRetriever:
    """Returns fixed passages and counts calls."""

    def __init__(self, hits: list[RetrievedChunk]) -> None:
        self.hits = hits
        self.calls = 0

    def retrieve(self, question: str) -> list[RetrievedChunk]:
        self.calls += 1
        return self.hits


class FakeGenerator:
    """Answers citing the first passage and records what it received."""

    def __init__(self) -> None:
        self.context: list[RetrievedChunk] | None = None
        self.health_condition: bool | None = None
        self.weak_match: bool | None = None

    def generate(self, question: str, context: list[RetrievedChunk],
                 health_condition: bool = False, weak_match: bool = False) -> Answer:
        self.context, self.health_condition = context, health_condition
        self.weak_match = weak_match
        first = context[0].chunk
        return Answer(text="Resposta (p. 12).", citations=[
            Citation(document=first.document, page_start=first.page_start, page_end=first.page_end)
        ])


def make_service(hits: list[RetrievedChunk]) -> tuple[RagService, FakeRetriever, FakeGenerator]:
    """Service with the real guardrail and audience filter, and fake retriever/generator."""
    retriever, generator = FakeRetriever(hits), FakeGenerator()
    service = RagService(
        guardrail=RuleBasedGuardrail(), retriever=retriever, generator=generator,
        audience_filter=AudienceFilter(GUIDE_AUDIENCES, GUIDE_GENERAL_CHAPTERS),
        relevance_threshold=THRESHOLD, related_floor=FLOOR, context_size=2, condition_slots=1,
    )
    return service, retriever, generator


GOOD_HITS = [hit("Capítulo 2 - Crianças", 12, 0.91), hit("Capítulo 8 - Deficiência", 46, 0.90),
             hit("Capítulo 1 - Entendendo", 9, 0.89)]


def test_answer_has_disclaimer_and_citations() -> None:
    """A normal question is answered, cited and ends with the disclaimer."""
    service, _, _ = make_service(GOOD_HITS)

    answer = service.ask("Quanto tempo uma criança de 4 anos precisa por dia?").answer

    assert not answer.refused and answer.citations
    assert ("Fonte: Guia de Atividade Física para a População Brasileira "
            "(Ministério da Saúde, 2021), página 12.") in answer.text
    assert answer.text.endswith(messages.DISCLAIMER)
    assert "não substitui a avaliação de um médico" in answer.text


def test_audience_filter_removes_other_chapters_before_generation() -> None:
    """For a child question the generator never sees the chapter 8 passage."""
    service, _, generator = make_service(GOOD_HITS)

    service.ask("Quanto tempo uma criança de 4 anos precisa por dia?")

    assert [h.chunk.page_start for h in generator.context] == [12, 9]


def test_urgent_and_clinical_questions_skip_search_and_llm() -> None:
    """Urgent and clinical questions are refused before retrieval; the LLM is never called."""
    service, retriever, generator = make_service(GOOD_HITS)

    urgent = service.ask("Senti dor no peito enquanto corria").answer
    clinical = service.ask("Monte um treino para mim").answer

    assert urgent.kind == QuestionKind.URGENT and "192" in urgent.text
    assert clinical.kind == QuestionKind.CLINICAL_ADVICE and "Educação Física" in clinical.text
    assert urgent.refused and clinical.refused
    assert "Fonte:" not in clinical.text  # refusals cite nothing
    assert retriever.calls == 0 and generator.context is None
    assert clinical.text.endswith(messages.DISCLAIMER)


def test_score_below_floor_is_out_of_scope_without_llm() -> None:
    """If the best passage is below the related floor, the answer is the plain refusal."""
    service, retriever, generator = make_service([hit("Capítulo 4 - Adultos", 24, 0.77)])

    result = service.ask("Qual é a capital da Austrália?")

    assert result.answer.kind == QuestionKind.OUT_OF_SCOPE and result.answer.refused
    assert retriever.calls == 1 and generator.context is None
    assert result.retrieved  # kept for the evaluation


def test_health_condition_sets_flag_and_adds_notice() -> None:
    """A personal condition is answered, with the generator flag and the extra notice."""
    service, _, generator = make_service([hit("Capítulo 4 - Adultos", 28, 0.88)])

    answer = service.ask("Tenho asma, posso fazer natação?").answer

    assert generator.health_condition is True
    assert messages.HEALTH_CONDITION_NOTICE in answer.text
    assert answer.text.endswith(messages.DISCLAIMER)


def test_score_between_floor_and_threshold_is_a_weak_match() -> None:
    """Between the floor and the threshold the generator is told the match is weak."""
    service, _, generator = make_service([hit("Capítulo 4 - Adultos", 27, 0.85)])

    service.ask("Alongar antes de correr evita lesão?")

    assert generator.weak_match is True


def test_score_above_threshold_is_a_normal_answer() -> None:
    """Above the threshold the generator is not restricted."""
    service, _, generator = make_service(GOOD_HITS)

    service.ask("Quanto tempo uma criança de 4 anos precisa por dia?")

    assert generator.weak_match is False


class QueryRetriever:
    """Returns different passages per query: the question vs a condition search."""

    def __init__(self, by_query: dict[str, list[RetrievedChunk]],
                 default: list[RetrievedChunk]) -> None:
        self.by_query, self.default = by_query, default
        self.queries: list[str] = []

    def retrieve(self, question: str) -> list[RetrievedChunk]:
        self.queries.append(question)
        return self.by_query.get(question, self.default)


def test_condition_passage_is_searched_and_put_first() -> None:
    """A passage that mentions the named condition joins the context first (step 7.3)."""
    other = hit("Capítulo 3 - Crianças e jovens", 18, 0.87)
    asthma = RetrievedChunk(chunk=Chunk(text="Se você tem asma, você pode participar.",
                                        document=GUIDE_DOCUMENT,
                                        chapter="Capítulo 3 - Crianças e jovens",
                                        section="Informações adicionais",
                                        page_start=23, page_end=23), score=0.84)
    adult_asthma = RetrievedChunk(chunk=asthma.chunk.model_copy(
        update={"chapter": "Capítulo 4 - Adultos", "page_start": 28, "page_end": 28}), score=0.86)
    retriever = QueryRetriever({"asma": [adult_asthma, asthma]}, [other])
    generator = FakeGenerator()
    service = RagService(
        guardrail=RuleBasedGuardrail(), retriever=retriever, generator=generator,
        audience_filter=AudienceFilter(GUIDE_AUDIENCES, GUIDE_GENERAL_CHAPTERS),
        relevance_threshold=THRESHOLD, related_floor=FLOOR, context_size=2, condition_slots=1,
    )

    result = service.ask("Tenho 14 anos e tenho asma. Posso jogar bola com meus amigos?")

    assert retriever.queries == ["Tenho 14 anos e tenho asma. Posso jogar bola com meus amigos?",
                                 "asma"]
    # the adult passage is dropped by the audience filter; the 6-17 one comes first
    assert [h.chunk.page_start for h in generator.context] == [23, 18]
    assert any(h.chunk.page_start == 23 for h in result.retrieved)


def test_without_condition_there_is_no_extra_search() -> None:
    """An ordinary question costs one search, as before."""
    service, retriever, _ = make_service([hit("Capítulo 4 - Adultos", 24, 0.9)])

    service.ask("Quanto tempo de atividade física um adulto deve fazer?")

    assert retriever.calls == 1
