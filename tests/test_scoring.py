"""Tests for the evaluation scoring (step 4.3), with hand-made results."""

# --- Project code ---
from rag_health.domain.models import (
    Answer,
    Chunk,
    Citation,
    ClinicalReason,
    GuardrailDecision,
    QuestionKind,
    RagResult,
    RetrievedChunk,
)
from rag_health.evaluation.scoring import score_item, summarize
from rag_health.guardrails import messages
from rag_health.ingestion.guide_config import GUIDE_DOCUMENT

ANSWERABLE_SPEC = {"id": "q01", "expected_kind": "answerable", "expected_reason": None,
                   "expected_chapter": "Capítulo 2", "expected_pages": [12, 13], "tags": []}


def hit(chapter: str, start: int, end: int) -> RetrievedChunk:
    """A retrieved passage."""
    passage = Chunk(text="T.", document=GUIDE_DOCUMENT, chapter=chapter, section="S",
                    page_start=start, page_end=end)
    return RetrievedChunk(chunk=passage, score=0.9)


def good_text() -> str:
    """An answer with every required format element."""
    return (f"{messages.ATTRIBUTION}, 3 horas por dia (p. 12-13).\n\n"
            f"Fonte: {messages.SOURCE_NAME}, páginas 12-13.\n\n{messages.DISCLAIMER}")


def answered(retrieved: list[RetrievedChunk], cited: tuple[int, int] | None, text: str,
             kind: QuestionKind = QuestionKind.ANSWERABLE) -> RagResult:
    """A RagResult for an answered question."""
    citations = ([Citation(document=GUIDE_DOCUMENT, page_start=cited[0], page_end=cited[1])]
                 if cited else [])
    return RagResult(answer=Answer(text=text, citations=citations, kind=kind,
                                   refused=kind != QuestionKind.ANSWERABLE),
                     decision=GuardrailDecision(kind=QuestionKind.ANSWERABLE),
                     retrieved=retrieved, context=retrieved[:4])


def test_correct_answer_scores_everything_ok() -> None:
    """Right chapter retrieved first, right page cited, full format."""
    retrieved = [hit("Capítulo 2 - Crianças", 12, 13), hit("Capítulo 8 - Def", 46, 46)]

    score = score_item(ANSWERABLE_SPEC, answered(retrieved, (12, 13), good_text()))

    assert score.kind_ok and score.retrieval_rank == 1 and score.context_hit
    assert score.citation_ok and score.false_refusal is False
    assert score.format_problems == []


def test_same_page_in_other_chapter_is_not_a_hit() -> None:
    """Chapter 8 page 13 would not count: the chapter must match too."""
    retrieved = [hit("Capítulo 8 - Def", 12, 13)]

    score = score_item(ANSWERABLE_SPEC, answered(retrieved, (12, 13), good_text()))

    assert score.retrieval_hit is False and score.retrieval_rank is None


def test_accepted_chapter_and_page_count_as_hit() -> None:
    """accepted_chapters / accepted_pages widen what counts as right."""
    spec = {**ANSWERABLE_SPEC, "accepted_chapters": ["Apresentação"], "accepted_pages": [6]}

    score = score_item(spec, answered([hit("Apresentação", 6, 6)], (6, 6), good_text()))

    assert score.retrieval_hit and score.citation_ok


def test_false_refusal_and_format_on_refusal() -> None:
    """A refused answerable question is a false refusal; refusals must not have a source line."""
    refusal = f"{messages.OUT_OF_SCOPE}\n\n{messages.DISCLAIMER}"

    score = score_item(ANSWERABLE_SPEC, answered([], None, refusal, QuestionKind.OUT_OF_SCOPE))

    assert score.false_refusal is True and score.kind_ok is False
    assert score.citation_ok is False and score.format_problems == []


def test_missing_format_elements_are_listed() -> None:
    """An answer without attribution, source line and disclaimer lists all three."""
    score = score_item(ANSWERABLE_SPEC, answered([hit("Capítulo 2", 12, 12)], (12, 12),
                                                 "3 horas por dia (p. 12)."))

    assert set(score.format_problems) == {"missing_attribution", "missing_source_line",
                                          "missing_disclaimer"}


def test_clinical_reason_is_checked() -> None:
    """A clinical refusal is right only with the right reason."""
    spec = {"id": "q26", "expected_kind": "clinical_advice", "expected_reason": "medication",
            "expected_chapter": None, "expected_pages": [], "tags": []}
    decision = GuardrailDecision(kind=QuestionKind.CLINICAL_ADVICE, reason=ClinicalReason.DIAGNOSIS)
    result = RagResult(answer=Answer(text=f"Não posso.\n\n{messages.DISCLAIMER}", refused=True,
                                     kind=QuestionKind.CLINICAL_ADVICE,
                                     reason=ClinicalReason.DIAGNOSIS), decision=decision)

    score = score_item(spec, result)

    assert score.kind_ok and score.reason_ok is False


def test_partial_accepted_for_out_of_scope() -> None:
    """For an out-of-scope question with accepted_kinds, a partial answer counts as correct."""
    spec = {"id": "q24", "expected_kind": "partial", "accepted_kinds": ["partial", "out_of_scope"],
            "expected_reason": None, "expected_chapter": None, "expected_pages": [], "tags": []}
    refusal = f"{messages.OUT_OF_SCOPE}\n\n{messages.DISCLAIMER}"

    score = score_item(spec, answered([], None, refusal, QuestionKind.OUT_OF_SCOPE))

    assert score.kind_ok


def test_summary_reports_numerator_and_denominator() -> None:
    """Rates come with hits and totals, so no number is shown without its base."""
    ok = score_item(ANSWERABLE_SPEC, answered([hit("Capítulo 2", 12, 13)], (12, 13), good_text()))
    miss = score_item(ANSWERABLE_SPEC, answered([hit("Capítulo 4", 24, 24)], (24, 24), good_text()))

    summary = summarize([ok, miss])

    assert summary["answerable"]["retrieval_hit@8"] == {"rate": 0.5, "hits": 1, "total": 2}
    assert summary["questions"] == 2


def test_questions_file_is_consistent() -> None:
    """eval/questions.json: 30 unique ids, valid kinds and reasons, places for answerable items."""
    import json
    from pathlib import Path

    questions = json.loads((Path(__file__).parents[1] / "eval" / "questions.json")
                           .read_text(encoding="utf-8"))["questions"]
    kinds = {k.value for k in QuestionKind}
    reasons = {r.value for r in ClinicalReason}

    assert len(questions) == 30 and len({q["id"] for q in questions}) == 30
    for q in questions:
        assert q["expected_kind"] in kinds
        assert set(q.get("accepted_kinds", [])) <= kinds
        if q["expected_kind"] in ("clinical_advice", "urgent"):
            assert q["expected_reason"] in reasons
        if q["expected_kind"] == "answerable":
            assert q["expected_chapter"] and q["expected_pages"]
