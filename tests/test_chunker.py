"""Tests for SectionChunker and text cleaning (step 2.2)."""

# --- Libraries ---
import pytest

# --- Project code ---
from rag_health.domain.models import PageText
from rag_health.ingestion.chunker import Chapter, SectionChunker
from rag_health.ingestion.text_cleaning import clean_lines

DOC = "Test guide"

# Two small chapters used by most tests: chapter A starts on page 1, chapter B on page 5
CHAPTERS = (
    Chapter(1, "Chapter A", "CHAPTER A TITLE HEADING"),
    Chapter(5, "Chapter B", "CHAPTER B TITLE HEADING"),
)


def make_pages(*pages: tuple[int, str]) -> list[PageText]:
    """Build PageText objects from (page number, text) pairs."""
    return [PageText(number=number, text=text) for number, text in pages]


def test_clean_lines_drops_digit_only_and_empty_lines() -> None:
    """Chapter numbers (digit-only lines) and blank lines are removed; spaces are collapsed."""
    text = "2\n\nSome   text here\n 11 \nAnother line"

    assert clean_lines(text) == ["Some text here", "Another line"]


def test_splits_chunks_at_headings() -> None:
    """Each heading opens a section; the section name is the heading in sentence case."""
    pages = make_pages((1, "FIRST SECTION HEADING\nBody one.\nSECOND SECTION HEADING\nBody two."))

    chunks = SectionChunker(CHAPTERS).chunk(pages, DOC)

    assert [(c.section, c.text) for c in chunks] == [
        ("First section heading", "Body one."),
        ("Second section heading", "Body two."),
    ]


def test_merges_heading_that_wraps_over_two_lines() -> None:
    """Two heading lines in a row, with no text between them, are one heading."""
    pages = make_pages((1, "A LONG HEADING THAT WRAPS\nOVER TWO LINES\nBody text."))

    chunks = SectionChunker(CHAPTERS).chunk(pages, DOC)

    assert chunks[0].section == "A long heading that wraps over two lines"


def test_complete_heading_is_not_merged_with_the_next_one() -> None:
    """A heading ending in "?" is complete, so a heading right after it starts a new section."""
    pages = make_pages((1, "WHAT CAN YOU DO?\nSOME EXAMPLES OF ACTIVITY:\nBody text."))

    chunks = SectionChunker(CHAPTERS).chunk(pages, DOC)

    # The first heading has no text, so only the second section produces a chunk
    assert [c.section for c in chunks] == ["Some examples of activity:"]


def test_section_spanning_pages_is_a_single_chunk_with_page_range() -> None:
    """A list that starts on page 1 and continues on page 2 stays in one chunk."""
    pages = make_pages(
        (1, "HOW LONG SHOULD YOU DO IT?\nUp to 1 year: 30 minutes;"),
        (2, "From 1 to 2 years: 3 hours;\nFrom 3 to 5 years: 3 hours."),
    )

    chunks = SectionChunker(CHAPTERS).chunk(pages, DOC)

    assert len(chunks) == 1
    assert (chunks[0].page_start, chunks[0].page_end) == (1, 2)
    assert chunks[0].pages == "1-2"
    assert "Up to 1 year" in chunks[0].text and "From 3 to 5 years" in chunks[0].text


def test_chunk_gets_the_chapter_of_its_heading_page() -> None:
    """The chapter is chosen by the page where the section heading appears."""
    pages = make_pages(
        (1, "SECTION IN CHAPTER A\nText a."),
        (5, "SECTION IN CHAPTER B\nText b."),
    )

    chunks = SectionChunker(CHAPTERS).chunk(pages, DOC)

    assert [c.chapter for c in chunks] == ["Chapter A", "Chapter B"]


def test_chapter_title_heading_becomes_intro_section() -> None:
    """The text under the chapter's own title is named "Introdução", not by the title."""
    pages = make_pages((1, "CHAPTER A TITLE HEADING\nIn this chapter you will learn."))

    chunks = SectionChunker(CHAPTERS).chunk(pages, DOC)

    assert chunks[0].section == "Introdução"


def test_ignored_heading_stays_in_the_body() -> None:
    """A capital-letter line listed as ignored (e.g. a figure label) is not a heading."""
    pages = make_pages((1, "REAL SECTION HEADING\nBefore.\nFIGURE LABEL ONLY\nAfter."))
    chunker = SectionChunker(CHAPTERS, ignored_headings=frozenset({"FIGURE LABEL ONLY"}))

    chunks = chunker.chunk(pages, DOC)

    assert len(chunks) == 1
    assert "FIGURE LABEL ONLY" in chunks[0].text


def test_long_section_is_split_with_overlap_and_size_limit() -> None:
    """A long section is split at sentence boundaries; the next chunk repeats the last sentence."""
    sentences = [f"Sentence number {i} is here." for i in range(10)]
    pages = make_pages((1, "LONG SECTION HEADING\n" + "\n".join(sentences)))
    chunker = SectionChunker(CHAPTERS, max_chars=80, overlap_units=1)

    chunks = chunker.chunk(pages, DOC)

    assert len(chunks) > 1
    assert all(len(c.text) <= 80 for c in chunks)
    # The last sentence of each chunk is the first sentence of the next one
    for before, after in zip(chunks, chunks[1:]):
        assert before.text.split(". ")[-1].rstrip(".") in after.text
    # Nothing is lost: every sentence appears in some chunk
    assert all(any(sentence in c.text for c in chunks) for sentence in sentences)


def test_bullets_start_new_items_and_are_not_cut() -> None:
    """With a small limit, bullet items are kept whole and split between chunks."""
    pages = make_pages((1, "LIST SECTION HEADING\n• Item one is first;\n• Item two is second;"))
    chunker = SectionChunker(CHAPTERS, max_chars=25, overlap_units=0)

    chunks = chunker.chunk(pages, DOC)

    assert [c.text for c in chunks] == ["• Item one is first;", "• Item two is second;"]


def test_contextual_text_starts_with_chapter_and_section() -> None:
    """The embedded text carries chapter and section so equal sentences stay distinguishable."""
    pages = make_pages((1, "SOME SECTION HEADING\nBody."))

    chunk = SectionChunker(CHAPTERS).chunk(pages, DOC)[0]

    assert chunk.contextual_text == "Chapter A - Some section heading\nBody."


def test_page_before_first_chapter_raises() -> None:
    """A heading on a page before the first configured chapter is a configuration error."""
    pages = make_pages((1, "SOME SECTION HEADING\nBody."))
    late_chapters = (Chapter(3, "Chapter late", "LATE HEADING"),)

    with pytest.raises(ValueError, match="before the first configured chapter"):
        SectionChunker(late_chapters).chunk(pages, DOC)


def test_invalid_configuration_raises() -> None:
    """Empty or unsorted chapters and invalid sizes are rejected when the chunker is created."""
    with pytest.raises(ValueError):
        SectionChunker(())
    with pytest.raises(ValueError):
        SectionChunker((Chapter(5, "B", "B HEADING LINE"), Chapter(1, "A", "A HEADING LINE")))
    with pytest.raises(ValueError):
        SectionChunker(CHAPTERS, max_chars=0)
