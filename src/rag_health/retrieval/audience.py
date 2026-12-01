"""Audience filter: keeps passages from the chapter of the audience the question is about.

Why: the guide repeats some recommendations in more than one chapter (e.g. the age table of
chapter 2 also appears in chapter 8, for people with disabilities). Without this filter, a
question about a 4-year-old child could be answered and cited with the chapter 8 passage.

Rules:
- one audience detected -> keep passages from that audience's chapter and from the general
  chapters (introduction, chapter 1); passages from other audiences are dropped;
- no audience or more than one -> nothing is filtered (safer than guessing);
- audiences marked overrides_age (pregnancy, disability) win over an age: their chapters cover
  every age, so "sou cadeirante e tenho 70 anos" goes to the disability chapter.
"""

# --- Libraries ---
import re  # re: age numbers

# --- Project code ---
from rag_health.domain.audience import Audience
from rag_health.domain.models import RetrievedChunk
from rag_health.text import normalize  # same normalization as the guardrail

__all__ = ["Audience", "AudienceFilter"]

# Age stated as "de 4 anos", "com 70 anos", "tenho 35 anos"
_AGE = re.compile(r"\b(?:de|com|tenho|tem|tinha) (\d{1,3}) anos\b")
# Words right before the match that turn it into a duration ("há MAIS DE 5 anos", "faz 3 anos")
_DURATION_BEFORE = re.compile(
    r"\b(ha|faz|fazem|durante|por|mais|menos|cerca|uns|umas|quase|apos|depois|desde)\s*$"
)


class AudienceFilter:
    """Drops passages that belong to a different audience than the one in the question."""

    def __init__(self, audiences: tuple[Audience, ...], general_chapters: tuple[str, ...]) -> None:
        """audiences: audience rules; general_chapters: chapter prefixes valid for everyone."""
        self._audiences = audiences
        self._general = general_chapters

    def detect(self, question: str) -> set[str]:
        """Chapter prefixes of the audiences found in the question (by words or by age)."""
        text = normalize(question)
        by_words = [a for a in self._audiences if a.pattern.search(text)]
        found = {a.chapter_prefix for a in by_words}
        if any(a.overrides_age for a in by_words):
            return found  # pregnancy / disability chapters cover every age
        for match in _AGE.finditer(text):
            if _DURATION_BEFORE.search(text[: match.start()]):
                continue  # "há mais de 5 anos" is a duration, not an age
            age = int(match.group(1))
            found |= {
                a.chapter_prefix for a in self._audiences
                if a.min_age is not None and a.min_age <= age <= (a.max_age or 200)
            }
        return found

    def apply(self, question: str, hits: list[RetrievedChunk]) -> list[RetrievedChunk]:
        """Keep the order of `hits`, removing other audiences' passages when exactly one audience
        is detected; if that would remove everything, return the hits unchanged."""
        audiences = self.detect(question)
        if len(audiences) != 1:
            return hits  # no audience or several: do not guess
        allowed = tuple(audiences) + self._general
        kept = [hit for hit in hits if hit.chunk.chapter.startswith(allowed)]
        return kept or hits
