"""Audience rule: words (or an age range) that identify who a question is about."""

# --- Libraries ---
import re  # re: compiled word patterns
from dataclasses import dataclass  # dataclass: small classes that only hold data


@dataclass(frozen=True)
class Audience:
    """One audience: the words that identify it and the chapter that covers it."""

    chapter_prefix: str  # e.g. "Capítulo 2"
    pattern: re.Pattern[str]  # words that identify the audience (on normalized text)
    min_age: int | None = None  # age range of the audience, when it is defined by age
    max_age: int | None = None
    overrides_age: bool = False  # when found by words, a stated age is ignored
