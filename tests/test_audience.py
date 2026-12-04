"""Tests for the audience filter with the guide's audience rules (step 3.4)."""

# --- Libraries ---
import pytest

from rag_health.domain.models import Chunk, RetrievedChunk

# --- Project code ---
from rag_health.ingestion.guide_config import (
    GUIDE_AUDIENCES,
    GUIDE_DOCUMENT,
    GUIDE_GENERAL_CHAPTERS,
)
from rag_health.retrieval.audience import AudienceFilter

FILTER = AudienceFilter(GUIDE_AUDIENCES, GUIDE_GENERAL_CHAPTERS)


def hit(chapter: str, page: int) -> RetrievedChunk:
    """A retrieved passage from the given chapter."""
    chunk = Chunk(text="Texto.", document=GUIDE_DOCUMENT, chapter=chapter, section="Seção",
                  page_start=page, page_end=page)
    return RetrievedChunk(chunk=chunk, score=0.9)


# Mirrors the real search for the 4-year-old question: chapter 2, then chapter 8, then adults
HITS = [hit("Capítulo 2 - Crianças", 12), hit("Capítulo 8 - Deficiência", 46),
        hit("Capítulo 4 - Adultos", 24), hit("Capítulo 1 - Entendendo", 9)]


@pytest.mark.parametrize(("question", "expected"), [
    ("Quanto tempo uma criança de 4 anos precisa?", {"Capítulo 2"}),
    ("Meu bebê pode ficar de bruços?", {"Capítulo 2"}),
    ("Quanto tempo um adolescente deve se exercitar?", {"Capítulo 3"}),
    ("Tenho 35 anos, quantos minutos por semana?", {"Capítulo 4"}),
    ("Tenho 70 anos, que atividades posso fazer?", {"Capítulo 5"}),
    ("Estou grávida, quanto tempo posso caminhar?", {"Capítulo 7"}),
    ("Quem usa cadeira de rodas pode fazer o quê?", {"Capítulo 8"}),
    ("Sou cadeirante e tenho 70 anos, o que devo fazer?", {"Capítulo 8"}),  # overrides age
    ("Tenho 32 anos e estou amamentando, posso correr?", {"Capítulo 7"}),
    ("Faço academia há 2 anos, preciso de mais?", set()),  # duration, not age
    ("Parei de correr há mais de 5 anos, quanto devo caminhar?", set()),  # duration
    ("Faço musculação faz uns 3 anos, está bom?", set()),  # duration
    ("Meu pai de 72 anos caminha há mais de 10 anos, precisa de mais?", {"Capítulo 5"}),
    ("Quanto tempo de atividade física devo fazer?", set()),
])
def test_detects_audience_by_words_and_age(question: str, expected: set[str]) -> None:
    """Audience comes from words (bebê, idoso...) or from a stated age."""
    assert FILTER.detect(question) == expected


def test_single_audience_drops_other_audiences_but_keeps_general() -> None:
    """For a child question, chapters 8 and 4 go away; chapter 1 (general) stays."""
    kept = FILTER.apply("Quanto tempo uma criança de 4 anos precisa?", HITS)

    assert [h.chunk.page_start for h in kept] == [12, 9]


def test_no_or_several_audiences_filter_nothing() -> None:
    """Without an audience, or with two, all passages are kept in the same order."""
    assert FILTER.apply("Quanto tempo devo fazer?", HITS) == HITS
    assert FILTER.apply("Sou idoso e caminho com meu neto adolescente, quanto tempo?", HITS) == HITS


def test_disability_wins_over_age() -> None:
    """A child with a disability goes to chapter 8, which covers every age."""
    kept = FILTER.apply("Meu filho de 4 anos tem deficiência, quanto tempo?", HITS)

    assert [h.chunk.page_start for h in kept] == [46, 9]


def test_filter_never_empties_the_context() -> None:
    """If no passage matches the audience, the original passages are returned."""
    only_adults = [hit("Capítulo 4 - Adultos", 24)]

    assert FILTER.apply("Quanto tempo um idoso deve fazer?", only_adults) == only_adults
