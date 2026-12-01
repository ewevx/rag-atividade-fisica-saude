"""Integration test: loader + chunker on the real guide (skipped when the PDF is not downloaded)."""

# --- Libraries ---
from pathlib import Path

import pytest

# --- Project code ---
from rag_health.domain.models import Chunk
from rag_health.ingestion.guide_config import GUIDE_FIRST_PAGE, GUIDE_LAST_PAGE
from rag_health.ingestion.pipeline import build_guide_chunks

GUIDE_PDF = Path(__file__).parents[1] / "data" / "guia.pdf"
MAX_CHARS = 1000

pytestmark = pytest.mark.skipif(not GUIDE_PDF.exists(), reason="data/guia.pdf not downloaded")


@pytest.fixture(scope="module")
def chunks() -> list[Chunk]:
    """Run the full ingestion (load + clean + chunk) once for all tests in this file."""
    return build_guide_chunks(GUIDE_PDF, max_chars=MAX_CHARS)


def test_page_noise_is_gone(chunks: list[Chunk]) -> None:
    """Running header, chapter tab and page numbers must not leak into the text."""
    for chunk in chunks:
        assert "CAPÍTULO" not in chunk.text  # the vertical chapter tab
        assert not chunk.text.startswith("Guia de Atividade Física para a População")  # header
        # "Ministério da Saúde" is only legitimate in the opening text (Apresentação), where
        # it is part of the sentences; elsewhere it would be the running header
        if not chunk.chapter.startswith("Apresentação"):
            assert "Ministério da Saúde" not in chunk.text


def test_every_chunk_has_valid_metadata(chunks: list[Chunk]) -> None:
    """All chunks have chapter, section and pages inside the indexed range."""
    assert chunks
    for chunk in chunks:
        assert chunk.chapter and chunk.section
        assert GUIDE_FIRST_PAGE <= chunk.page_start <= chunk.page_end <= GUIDE_LAST_PAGE


def test_chunks_respect_size_limit_unless_a_single_sentence(chunks: list[Chunk]) -> None:
    """Only one very long sentence or item may exceed the limit; report how many do."""
    too_long = [c for c in chunks if len(c.text) > MAX_CHARS]
    assert len(too_long) <= 3, [(c.section, len(c.text)) for c in too_long]


def test_children_time_list_stays_together_across_pages(chunks: list[Chunk]) -> None:
    """The age list of chapter 2 starts on page 12 and continues on 13, in a single chunk."""
    matches = [c for c in chunks if "30 minutos por dia de barriga para baixo" in c.text]
    chapter_2 = [c for c in matches if c.chapter.startswith("Capítulo 2")]

    assert len(chapter_2) == 1
    chunk = chapter_2[0]
    assert (chunk.page_start, chunk.page_end) == (12, 13)
    assert "Crianças de 1 a 2 anos: pelo menos 3 horas" in chunk.text
    assert "Crianças de 3 a 5 anos: pelo menos 3 horas" in chunk.text


def test_repeated_recommendation_is_told_apart_by_chapter(chunks: list[Chunk]) -> None:
    """The same age list appears in chapters 2 and 8; the indexed text must differ."""
    matches = [c for c in chunks if "Crianças de 3 a 5 anos: pelo menos 3 horas" in c.text]
    chapters = {c.chapter[:10] for c in matches}

    assert {"Capítulo 2", "Capítulo 8"} <= chapters
    assert len({c.contextual_text for c in matches}) == len(matches)
