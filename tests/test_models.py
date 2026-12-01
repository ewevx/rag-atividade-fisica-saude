"""Tests for the domain models (step 2.2)."""

# --- Libraries ---
import pytest

# --- Project code ---
from rag_health.domain.models import Chunk, Citation


def make_chunk(page_start: int, page_end: int) -> Chunk:
    """Build a chunk with the given page range."""
    return Chunk(
        text="Text.", document="Doc", chapter="Chapter", section="Section",
        page_start=page_start, page_end=page_end,
    )


def test_chunk_rejects_inverted_page_range() -> None:
    """page_end before page_start is invalid."""
    with pytest.raises(ValueError):
        make_chunk(page_start=13, page_end=12)


def test_page_label_for_single_page_and_range() -> None:
    """The label is "12" for one page and "12-13" for a range."""
    assert make_chunk(12, 12).pages == "12"
    assert make_chunk(12, 13).pages == "12-13"
    assert Citation(document="Doc", page_start=12, page_end=13).pages == "12-13"
