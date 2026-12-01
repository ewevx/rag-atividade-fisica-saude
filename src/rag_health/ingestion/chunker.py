"""Section chunker: turns cleaned page text into chunks that follow the document's headings.

Why by section and not by page: a section can start on one page and end on the next, and a
page-based split would cut lists in half. Each chunk keeps its chapter, its section and the
range of PDF pages it comes from, so answers can cite the exact pages.
"""

# --- Libraries ---
import re  # re: regular expressions
from dataclasses import dataclass, field  # dataclass: small classes that only hold data

# --- Project models and helpers ---
from rag_health.domain.models import Chunk, PageText
from rag_health.ingestion.text_cleaning import clean_lines

# A heading is a line made only of capital letters, digits and light punctuation (10+ characters)
_HEADING = re.compile(r"[A-ZÀ-ÚÇ0-9 ,!?\-–:]{10,}")
# A line starting with a bullet begins a new list item
_BULLET = re.compile(r"[•●]\s")
# A line ending like this closes a sentence or a list item
_SENTENCE_END = re.compile(r"[.!?;:]$")
# A heading ending like this is complete, so the next heading line is a new heading
_HEADING_END = re.compile(r"[?:!]$")


@dataclass(frozen=True)
class Chapter:
    """Where a chapter starts and how its title appears in the document."""

    first_page: int  # PDF page where the chapter starts
    title: str  # title shown to the user, e.g. "Capítulo 4 - Atividade física para adultos"
    heading: str  # the chapter's heading exactly as printed (capitals), to spot its intro


@dataclass(frozen=True)
class _Line:
    """One cleaned line of text and the PDF page it comes from."""

    page: int
    text: str


@dataclass(frozen=True)
class _Unit:
    """A sentence or list item: the smallest piece the chunker never cuts in half."""

    text: str
    page_start: int
    page_end: int


@dataclass
class _Section:
    """A heading with the body lines that follow it."""

    heading: str
    page: int  # page where the heading appears
    body: list[_Line] = field(default_factory=list)  # each section gets its own list


class SectionChunker:
    """Splits pages into chunks by section, adding chapter, section and page range to each."""

    def __init__(
        self,
        chapters: tuple[Chapter, ...],
        ignored_headings: frozenset[str] = frozenset(),
        max_chars: int = 1000,
        overlap_units: int = 1,
        intro_label: str = "Introdução",
    ) -> None:
        """Configure the chunker.

        chapters: chapters in page order. ignored_headings: capital-letter lines that are not
        real headings (e.g. figure labels). max_chars: soft size limit of a chunk.
        overlap_units: sentences repeated at the start of the next chunk of a long section.
        intro_label: section name given to the text that opens a chapter.
        """
        if not chapters:
            raise ValueError("chapters must not be empty")
        if [c.first_page for c in chapters] != sorted(c.first_page for c in chapters):
            raise ValueError("chapters must be in page order")
        if max_chars < 1 or overlap_units < 0:
            raise ValueError("max_chars must be >= 1 and overlap_units >= 0")
        self._chapters = chapters
        self._ignored_headings = ignored_headings
        self._max_chars = max_chars
        self._overlap_units = overlap_units
        self._intro_label = intro_label

    def chunk(self, pages: list[PageText], document: str) -> list[Chunk]:
        """Return the chunks of `document`, in reading order."""
        chunks: list[Chunk] = []
        for section in self._split_sections(pages):
            if not section.body:
                continue  # a heading with no text under it has nothing to index
            chapter = self._chapter_for_page(section.page)
            section_name = self._section_name(section.heading, chapter)
            units = self._to_units(section.body)
            for group in self._pack(units):
                chunks.append(
                    Chunk(
                        text=" ".join(unit.text for unit in group),
                        document=document,
                        chapter=chapter.title,
                        section=section_name,
                        page_start=min(unit.page_start for unit in group),
                        page_end=max(unit.page_end for unit in group),
                    )
                )
        return chunks

    def _split_sections(self, pages: list[PageText]) -> list[_Section]:
        """Walk the lines in order, opening a new section at every heading."""
        sections: list[_Section] = []
        for page in pages:
            for text in clean_lines(page.text):
                line = _Line(page=page.number, text=text)
                if self._is_heading(text):
                    current = sections[-1] if sections else None
                    # Two heading lines in a row with no text between them are one heading
                    # that wraps over two lines, unless the first one is already complete
                    if current and not current.body and not _HEADING_END.search(current.heading):
                        current.heading += " " + text
                    else:
                        sections.append(_Section(heading=text, page=page.number))
                else:
                    if not sections:  # text before the first heading
                        sections.append(_Section(heading="", page=page.number))
                    sections[-1].body.append(line)
        return sections

    def _is_heading(self, text: str) -> bool:
        """True when the line looks like a heading and was not listed as a false positive."""
        return bool(_HEADING.fullmatch(text)) and text not in self._ignored_headings

    def _chapter_for_page(self, page: int) -> Chapter:
        """Return the chapter that contains `page` (the last one starting at or before it)."""
        current = None
        for chapter in self._chapters:
            if chapter.first_page <= page:
                current = chapter
        if current is None:
            raise ValueError(f"page {page} is before the first configured chapter")
        return current

    def _section_name(self, heading: str, chapter: Chapter) -> str:
        """Readable section name; the chapter's own title heading becomes the intro section."""
        if not heading or heading == chapter.heading:
            return self._intro_label
        return heading.capitalize()  # "QUANTO TEMPO?" -> "Quanto tempo?"

    @staticmethod
    def _to_units(lines: list[_Line]) -> list[_Unit]:
        """Group wrapped lines into sentences or list items, remembering their pages."""
        units: list[_Unit] = []
        texts: list[str] = []  # lines of the unit being built
        pages: list[int] = []

        def flush() -> None:
            """Close the unit being built, if any."""
            if texts:
                units.append(_Unit(" ".join(texts), min(pages), max(pages)))
                texts.clear()
                pages.clear()

        for line in lines:
            if _BULLET.match(line.text):
                flush()  # a bullet always starts a new item
            texts.append(line.text)
            pages.append(line.page)
            if _SENTENCE_END.search(line.text):
                flush()  # the line closes a sentence or an item
        flush()
        return units

    def _pack(self, units: list[_Unit]) -> list[list[_Unit]]:
        """Pack units into groups of at most max_chars, repeating a few units between groups."""
        groups: list[list[_Unit]] = []
        current: list[_Unit] = []
        for unit in units:
            if current and self._size(current + [unit]) > self._max_chars:
                groups.append(current)
                # Start the next group with the last unit(s) of this one, if they still fit
                overlap = current[-self._overlap_units :] if self._overlap_units else []
                current = overlap if self._size(overlap + [unit]) <= self._max_chars else []
            current.append(unit)
        if current:
            groups.append(current)
        return groups

    @staticmethod
    def _size(units: list[_Unit]) -> int:
        """Length of the text the units would produce when joined with single spaces."""
        return sum(len(unit.text) for unit in units) + max(len(units) - 1, 0)
