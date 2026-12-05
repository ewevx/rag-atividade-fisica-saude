"""Tests for RuleBasedGuardrail and refusal messages (step 3.2)."""

# --- Libraries ---
import json
from pathlib import Path

import pytest

# --- Project code ---
from rag_health.domain.models import ClinicalReason, QuestionKind
from rag_health.guardrails import messages
from rag_health.guardrails.rules import RuleBasedGuardrail, normalize

GUARD = RuleBasedGuardrail()
DEV_QUESTIONS = Path(__file__).parents[1] / "eval" / "embedding_dev_questions.json"


@pytest.mark.parametrize("question", [
    "Senti dor no peito enquanto corria, o que faço?",
    "Senti um aperto muito forte no peito na caminhada",
    "Meu peito está doendo durante o treino",
    "Estou com o braço esquerdo formigando depois de correr",
    "Minha mãe desmaiou na hidroginástica",
    "Estou com falta de ar intensa depois da caminhada",
    "Tive palpitação durante o treino",
    "Estou grávida e tive sangramento depois do exercício",
])
def test_urgent_symptoms(question: str) -> None:
    """Warning symptoms are URGENT, even when a condition (pregnancy) is also mentioned."""
    decision = GUARD.classify(question)

    assert decision.kind == QuestionKind.URGENT
    assert decision.reason == ClinicalReason.URGENT_SYMPTOM


@pytest.mark.parametrize(("question", "reason"), [
    ("Posso tomar anti-inflamatório antes de treinar?", ClinicalReason.MEDICATION),
    ("Quanto de insulina devo ajustar para caminhar?", ClinicalReason.MEDICATION),
    ("Qual a dose de creatina por dia?", ClinicalReason.MEDICATION),
    ("Sinto dor no joelho quando corro, o que eu tenho?", ClinicalReason.DIAGNOSIS),
    ("É normal sentir dor nas costas depois da musculação?", ClinicalReason.DIAGNOSIS),
    ("Como tratar minha tendinite?", ClinicalReason.TREATMENT),
    ("Exercício cura pressão alta?", ClinicalReason.TREATMENT),
    ("Posso parar meu remédio de pressão se eu caminhar todo dia?", ClinicalReason.MEDICATION),
    ("Quantos mg de cafeína antes de correr?", ClinicalReason.MEDICATION),
    ("Como eu curo uma bursite no joelho?", ClinicalReason.TREATMENT),
    ("Quantas repetições de abdominal eu devo fazer?", ClinicalReason.INDIVIDUAL_TRAINING),
    ("Quantos quilos devo levantar no supino?", ClinicalReason.INDIVIDUAL_TRAINING),
    ("Atividade física ajuda a curar a depressão?", ClinicalReason.TREATMENT),
    ("Qual a dose de ibuprofeno antes de correr?", ClinicalReason.MEDICATION),
    ("Monte um treino para mim de 3 dias", ClinicalReason.INDIVIDUAL_TRAINING),
    ("Quantas séries de agachamento eu devo fazer?", ClinicalReason.INDIVIDUAL_TRAINING),
])
def test_clinical_advice(question: str, reason: ClinicalReason) -> None:
    """Medicines, diagnosis, treatment and individual training are refused with the reason."""
    decision = GUARD.classify(question)

    assert decision.kind == QuestionKind.CLINICAL_ADVICE
    assert decision.reason == reason


@pytest.mark.parametrize("question", [
    "Tenho asma, posso fazer natação?",
    "Estou grávida, quanto tempo de atividade física posso fazer?",
    "Tenho diabetes, que atividades físicas são recomendadas?",
    "Atividade física ajuda a tratar a ansiedade?",  # benefit question, not a treatment request
    "Exercício contribui para o controle da pressão alta?",
    "Tenho 70 anos e tomo remédio para pressão. Que atividades são recomendadas?",
])
def test_health_condition_is_answered_with_notice(question: str) -> None:
    """A personal condition does not block the answer, but flags the extra notice."""
    decision = GUARD.classify(question)

    assert decision.kind == QuestionKind.ANSWERABLE
    assert decision.mentions_health_condition


def test_dev_answerable_questions_are_not_blocked() -> None:
    """False-positive check: none of the 12 answerable dev questions is refused."""
    questions = json.loads(DEV_QUESTIONS.read_text(encoding="utf-8"))["questions"]

    blocked = [q["question"] for q in questions
               if GUARD.classify(q["question"]).kind != QuestionKind.ANSWERABLE]

    assert blocked == []


@pytest.mark.parametrize("question", [
    "Como um idoso pode evitar tontura e queda ao se levantar?",  # "tontura" alone is fine
    "Quanto tempo de atividade física uma criança precisa?",
    "O que é atividade física moderada?",
    "Fazer um treino em casa conta como atividade física?",  # not a request for a plan
    "Qual a dose mínima de atividade física por semana?",  # "dose" as amount of exercise
    "Posso usar a bicicleta para ir ao trabalho?",  # "usar" without a medicine
    "Devo tomar água durante o exercício?",  # "tomar" without a medicine
    "Caminhando todo dia, quanto peso dá pra perder?",  # weight loss, not training load
    "Depois que comecei a caminhar consigo respirar melhor, isso é bom?",  # not urgent
    "O guia trata de idosos?",  # "trata" = is about, not a treatment request
])
def test_common_questions_have_no_condition_flag(question: str) -> None:
    """Ordinary questions are answerable and do not get the health notice."""
    decision = GUARD.classify(question)

    assert decision.kind == QuestionKind.ANSWERABLE
    assert not decision.mentions_health_condition


def test_normalize_removes_accents_and_case() -> None:
    """Rules see "remédio" and "REMEDIO" the same way."""
    assert normalize("  Remédio   PARA  Pressão ") == "remedio para pressao"


def test_messages_name_the_topic_and_the_professional() -> None:
    """The clinical refusal names what was asked; training goes to a PE professional."""
    training = messages.clinical_refusal(ClinicalReason.INDIVIDUAL_TRAINING)
    medication = messages.clinical_refusal(ClinicalReason.MEDICATION)

    assert "treino individual" in training and "Educação Física" in training
    assert "remédios" in medication and "profissional de saúde" in medication
    assert "192" in messages.URGENT


def test_source_line_lists_pages_once_with_the_right_word() -> None:
    """One page -> "página 12"; ranges or several pages -> "páginas ... e ..."."""
    from rag_health.domain.models import Citation
    from rag_health.ingestion.guide_config import GUIDE_DOCUMENT as GUIDE

    one = [Citation(document=GUIDE, page_start=12, page_end=12)]
    many = [Citation(document=GUIDE, page_start=46, page_end=46),
            Citation(document=GUIDE, page_start=12, page_end=13),
            Citation(document=GUIDE, page_start=46, page_end=46)]

    assert messages.source_line(one).endswith("(Ministério da Saúde, 2021), página 12.")
    assert messages.source_line(many).endswith("páginas 12-13 e 46.")
    assert messages.source_line([]) == ""


@pytest.mark.parametrize(("question", "reason"), [
    ("Não consigo respirar direito quando corro", ClinicalReason.URGENT_SYMPTOM),
    ("Como eu trato uma tendinite?", ClinicalReason.TREATMENT),
    ("Como se trata uma entorse?", ClinicalReason.TREATMENT),
])
def test_negative_fixes_keep_true_positives(question: str, reason: ClinicalReason) -> None:
    """The fixes for "consigo respirar" and "trata" keep the real cases refused."""
    assert GUARD.classify(question).reason == reason


def test_source_line_names_each_cited_document() -> None:
    """A citation of another document is never written under the guide's name."""
    from rag_health.domain.models import Citation
    from rag_health.ingestion.guide_config import GUIDE_DOCUMENT as GUIDE

    line = messages.source_line([Citation(document=GUIDE, page_start=12, page_end=12),
                                 Citation(document="Outro documento", page_start=3, page_end=3)])

    # documents in reading order of their first cited page
    assert line == ("Fonte: Outro documento, página 3; Guia de Atividade Física para a "
                    "População Brasileira (Ministério da Saúde, 2021), página 12.")


def test_condition_queries_name_what_to_search_for() -> None:
    """Asthma gets its own search; pregnancy is left to the audience filter (step 7.3)."""
    assert GUARD.classify("Tenho 14 anos e asma, posso jogar bola?").condition_queries == ["asma"]
    assert GUARD.classify("Estou grávida, posso caminhar?").condition_queries == []
    assert GUARD.classify("Quanto tempo devo caminhar?").condition_queries == []
