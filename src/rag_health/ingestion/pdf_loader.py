"""PDF reading: extracts text page by page, keeping the page number.

Uses pdfplumber because it orders the text by its position on the page (as a person reads it).
pypdf follows the order of the PDF file instead, which put a text box of the guide (page 13)
under the wrong heading.
"""

# --- Libraries ---
from pathlib import Path  # Path: location of the PDF file

import pdfplumber  # pdfplumber: opens the PDF and extracts text by position

# --- Project models ---
from rag_health.domain.models import PageText


class PdfPageLoader:
    """Extracts the text of a PDF page by page, keeping the PDF page number (starting at 1).

    Implements the DocumentLoader contract (domain/protocols.py).
    """

    def __init__(
        self,
        first_page: int = 1,
        last_page: int | None = None,
        header_height: float = 0.0,
        footer_height: float = 0.0,
    ) -> None:
        """Set the page range to read and the page margins to ignore.

        last_page=None means "until the end". header_height and footer_height are in PDF points
        and cut the running header and page number off every page before extracting the text.
        """
        # Validate the settings at creation time so it fails early with a clear message
        if first_page < 1:
            raise ValueError("first_page must be >= 1")
        if last_page is not None and last_page < first_page:
            raise ValueError("last_page must be >= first_page")
        if header_height < 0 or footer_height < 0:
            raise ValueError("header_height and footer_height must be >= 0")
        self._first_page = first_page  # the leading "_" marks internal use of the class
        self._last_page = last_page
        self._header_height = header_height
        self._footer_height = footer_height

    def load(self, path: Path) -> list[PageText]:
        """Read the PDF at `path` and return one PageText per page inside the configured range."""
        with pdfplumber.open(path) as pdf:
            total_pages = len(pdf.pages)

            # Asking for a page that does not exist is a caller error: raise instead of returning []
            if self._first_page > total_pages:
                raise ValueError(
                    f"first_page {self._first_page} is beyond the document ({total_pages} pages)"
                )

            # If the requested last page goes past the end, use the real last page
            last_page = min(self._last_page or total_pages, total_pages)

            return [
                # pdf.pages is 0-based while PDF page numbers are 1-based, hence "number - 1"
                # "or ''" covers pages without text, for which pdfplumber returns None
                PageText(
                    number=number,
                    text=self._crop(pdf.pages[number - 1]).extract_text() or "",
                )
                for number in range(self._first_page, last_page + 1)
            ]

    def _crop(self, page: "pdfplumber.page.Page") -> "pdfplumber.page.Page":
        """Return only the body of the page, without the header and footer bands."""
        if not (self._header_height or self._footer_height):
            return page  # nothing to cut
        if self._header_height + self._footer_height >= page.height:
            raise ValueError("header_height + footer_height must be smaller than the page height")
        # Bounding box = (left, top, right, bottom), measured from the top-left corner
        return page.crop((0, self._header_height, page.width, page.height - self._footer_height))
