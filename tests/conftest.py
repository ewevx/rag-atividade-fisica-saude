"""Helpers shared by the tests (pytest loads this file automatically).

It holds a minimal PDF generator so tests do not depend on external files.
"""

# --- Libraries ---
from collections.abc import Callable  # Callable: the "function" type in annotations
from pathlib import Path

import pytest  # pytest: test framework (fixtures)

# Type of a function that takes the page texts and returns the path of the PDF it created
PdfFactory = Callable[[list[str]], Path]


def _escape(text: str) -> str:
    """Escape \\, ( and ), which have a special meaning inside PDF text."""
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _build_pdf(page_texts: list[str]) -> bytes:
    """Build a minimal valid PDF with one line of text per page."""
    # PDF object numbering: 1 = catalog, 2 = page list, 3 = font,
    # then each page uses two numbers (the page and its content)
    page_ids = [4 + 2 * i for i in range(len(page_texts))]
    objects: list[bytes] = [
        b"<< /Type /Catalog /Pages 2 0 R >>",  # object 1: points to the page list
        (  # object 2: page list
            "<< /Type /Pages /Kids [%s] /Count %d >>"
            % (" ".join(f"{pid} 0 R" for pid in page_ids), len(page_texts))
        ).encode(),
        # object 3: Helvetica font with Portuguese accents (WinAnsi)
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    for pid, text in zip(page_ids, page_texts):
        # Page content: writes the text at position (72, 720) with font size 12
        stream = f"BT /F1 12 Tf 72 720 Td ({_escape(text)}) Tj ET".encode("cp1252")
        objects.append(  # page object (letter size, uses font F1, points to its content)
            (
                "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                "/Resources << /Font << /F1 3 0 R >> >> /Contents %d 0 R >>" % (pid + 1)
            ).encode()
        )
        objects.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")

    # Write the file: header, objects and, at the end, the xref table (position of each object)
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))  # remember where each object starts
        out += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    xref_at = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    for offset in offsets:
        out += b"%010d 00000 n \n" % offset
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects) + 1,
        xref_at,
    )
    return bytes(out)


@pytest.fixture
def make_pdf(tmp_path: Path) -> PdfFactory:
    """Fixture: returns a function that creates a test PDF in a temporary folder."""

    def factory(page_texts: list[str]) -> Path:
        path = tmp_path / "sample.pdf"  # tmp_path is removed by pytest when the test ends
        path.write_bytes(_build_pdf(page_texts))
        return path

    return factory
