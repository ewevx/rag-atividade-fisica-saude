"""Ingestion pipeline for the guide: PDF -> pages -> chunks (no indexing here)."""

# --- Libraries ---
from pathlib import Path

# --- Project code ---
from rag_health.domain.models import Chunk
from rag_health.ingestion.chunker import SectionChunker
from rag_health.ingestion.guide_config import (
    GUIDE_CHAPTERS,
    GUIDE_DOCUMENT,
    GUIDE_FIRST_PAGE,
    GUIDE_FOOTER_HEIGHT,
    GUIDE_HEADER_HEIGHT,
    GUIDE_IGNORED_HEADINGS,
    GUIDE_LAST_PAGE,
)
from rag_health.ingestion.pdf_loader import PdfPageLoader

DEFAULT_MAX_CHARS = 1000  # chunk size validated in steps 2.2 and 2.3


def build_guide_chunks(pdf_path: Path, max_chars: int = DEFAULT_MAX_CHARS) -> list[Chunk]:
    """Load the guide PDF and split it into chunks with the guide-specific settings."""
    loader = PdfPageLoader(
        first_page=GUIDE_FIRST_PAGE,
        last_page=GUIDE_LAST_PAGE,
        header_height=GUIDE_HEADER_HEIGHT,
        footer_height=GUIDE_FOOTER_HEIGHT,
    )
    chunker = SectionChunker(
        GUIDE_CHAPTERS, ignored_headings=GUIDE_IGNORED_HEADINGS, max_chars=max_chars
    )
    return chunker.chunk(loader.load(pdf_path), GUIDE_DOCUMENT)
