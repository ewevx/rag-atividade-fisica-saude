"""Line-level text cleaning applied to the text of each page before chunking."""

# --- Libraries ---
import re  # re: regular expressions

# A line made only of 1 to 3 digits is layout noise here (e.g. the chapter number in the page
# corner), never content
_DIGITS_ONLY = re.compile(r"\d{1,3}")


def clean_lines(text: str) -> list[str]:
    """Split page text into lines, collapse repeated spaces and drop empty or digit-only lines."""
    lines: list[str] = []
    for raw_line in text.splitlines():
        line = " ".join(raw_line.split())  # split() with no argument collapses any whitespace run
        if not line or _DIGITS_ONLY.fullmatch(line):
            continue
        lines.append(line)
    return lines
