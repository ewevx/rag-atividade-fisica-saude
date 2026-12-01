"""Small text helpers shared by several layers (no project dependencies)."""

# --- Libraries ---
import unicodedata  # unicodedata: removes accents so "remédio" and "remedio" compare equal


def normalize(text: str) -> str:
    """Lowercase, strip accents and collapse spaces."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    without_accents = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join(without_accents.split())
