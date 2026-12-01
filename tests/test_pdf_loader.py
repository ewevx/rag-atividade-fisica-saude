"""Tests for PdfPageLoader (step 2.1)."""

# --- Libraries ---
from pathlib import Path

import pytest

# --- Project code and test helpers ---
from rag_health.ingestion.pdf_loader import PdfPageLoader
from tests.conftest import PdfFactory

# Path of the real guide; the integration test only runs if the file is downloaded
GUIDE_PDF = Path(__file__).parents[1] / "data" / "guia.pdf"


def test_keeps_pdf_page_numbers(make_pdf: PdfFactory) -> None:
    """Each page must come out with its PDF page number, starting at 1."""
    pages = PdfPageLoader().load(make_pdf(["primeira", "segunda", "terceira"]))

    assert [page.number for page in pages] == [1, 2, 3]
    assert [page.text.strip() for page in pages] == ["primeira", "segunda", "terceira"]


def test_respects_page_range(make_pdf: PdfFactory) -> None:
    """With first_page=2 and last_page=3, only pages 2 and 3 are read."""
    pages = PdfPageLoader(first_page=2, last_page=3).load(make_pdf(["a", "b", "c", "d"]))

    assert [page.number for page in pages] == [2, 3]


def test_last_page_beyond_document_is_clamped(make_pdf: PdfFactory) -> None:
    """Asking for a last page beyond the document reads until the end, without error."""
    pages = PdfPageLoader(first_page=2, last_page=99).load(make_pdf(["a", "b", "c"]))

    assert [page.number for page in pages] == [2, 3]


def test_first_page_beyond_document_raises(make_pdf: PdfFactory) -> None:
    """Asking for a first page that does not exist must raise, not return an empty list."""
    with pytest.raises(ValueError, match="beyond the document"):
        PdfPageLoader(first_page=5).load(make_pdf(["a", "b"]))


@pytest.mark.parametrize(("first", "last"), [(0, None), (3, 2)])  # runs the test once per pair
def test_invalid_range_raises(first: int, last: int | None) -> None:
    """Invalid ranges (page 0, or end before start) fail when the loader is created."""
    with pytest.raises(ValueError):
        PdfPageLoader(first_page=first, last_page=last)


def test_blank_page_gives_empty_text(make_pdf: PdfFactory) -> None:
    """A page without text comes back with empty text, not with an error."""
    pages = PdfPageLoader().load(make_pdf(["texto", ""]))

    assert pages[1].text.strip() == ""


def test_preserves_accents(make_pdf: PdfFactory) -> None:
    """Portuguese accents and cedilla must not be lost during extraction."""
    pages = PdfPageLoader().load(make_pdf(["ATIVIDADE FÍSICA PARA CRIANÇAS"]))

    assert "ATIVIDADE FÍSICA PARA CRIANÇAS" in pages[0].text


@pytest.mark.skipif(not GUIDE_PDF.exists(), reason="data/guia.pdf not downloaded")
def test_real_guide_pages_match_analysis() -> None:
    """Integration test: the real guide matches what the step 1.1 analysis found."""
    pages = PdfPageLoader().load(GUIDE_PDF)

    assert len(pages) == 52  # 52 pages in the PDF
    assert "ATIVIDADE FÍSICA PARA CRIANÇAS DE ATÉ 5 ANOS" in pages[11].text  # PDF page 12
    assert pages[51].text.strip() == ""  # page 52 is blank
