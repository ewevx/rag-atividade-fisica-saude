"""Tests for the deterministic agent tools against the validated table (step 6.2)."""

# --- Libraries ---
import pytest

# --- Project code ---
from rag_health.agent.recommendations import RecommendationTable

TABLE = RecommendationTable()


@pytest.mark.parametrize(("age", "profile_id"), [
    (0, "bebe_ate_1_ano"), (2, "crianca_1_a_2"), (4, "crianca_3_a_5"), (6, "crianca_jovem_6_a_17"),
    (17, "crianca_jovem_6_a_17"), (18, "adulto"), (59, "adulto"), (60, "idoso"), (95, "idoso"),
])
def test_age_selects_the_validated_profile(age: int, profile_id: str) -> None:
    """Age boundaries follow decision 14 (adult 18-59, older adult 60+)."""
    assert TABLE.profile_for(age)["id"] == profile_id


def test_pregnancy_wins_over_age() -> None:
    """A pregnant person gets the chapter 7 profile whatever the age."""
    assert TABLE.profile_for(30, pregnant=True)["id"] == "gestante_pos_parto"


def test_recommendation_cites_pages_and_text() -> None:
    """The adult recommendation carries the 150/75 text and chapter 4 pages."""
    result = TABLE.recommendation(40)

    assert "150 minutos" in result.text and "75 minutos" in result.text
    assert result.chapter == "Capítulo 4" and 24 in result.pages


def test_older_adult_with_reduced_mobility_gets_chapter_8_rule() -> None:
    """Decision 14: chapter 8 balance rule only with reduced mobility or disability."""
    plain = TABLE.recommendation(70)
    reduced = TABLE.recommendation(70, reduced_mobility=True)

    assert "três ou mais dias" not in plain.text and "duas a três vezes" in plain.text
    assert "três ou mais dias" in reduced.text and 46 in reduced.pages


def test_missing_age_is_not_guessed() -> None:
    """Without age the tool asks for it instead of guessing."""
    assert TABLE.recommendation(None).ok is False


@pytest.mark.parametrize(("effort", "level"), [(1, "leve"), (4, "leve"), (5, "moderada"),
                                               (6, "moderada"), (7, "vigorosa"), (8, "vigorosa")])
def test_effort_scale_matches_page_9(effort: int, level: str) -> None:
    """Efforts 1-8 follow the guide's scale exactly, without notices."""
    result = TABLE.classify_effort(effort)

    assert f"intensidade {level}" in result.text and result.notices == [] and result.pages == [9]


def test_effort_above_scale_is_vigorous_with_notice() -> None:
    """Decision 14: 9 or 10 is vigorous, with a notice that the scale goes to 8."""
    result = TABLE.classify_effort(9)

    assert "vigorosa" in result.text and "vai até 8" in result.notices[0]
    assert TABLE.classify_effort(11).ok is False


def test_adult_week_uses_vigorous_factor_with_notice() -> None:
    """3x30 moderate + 2x20 vigorous = 90 + 2*40 = 170 equivalent minutes, with the notice."""
    result = TABLE.weekly_sum(40, [
        {"minutos": 30, "vezes_por_semana": 3, "intensidade": "moderada"},
        {"minutos": 20, "vezes_por_semana": 2, "intensidade": "vigorosa"},
    ])

    assert "Equivalente em atividade moderada: 170 min" in result.text
    assert "Atinge a referência: sim" in result.text
    assert any("aproximação" in notice for notice in result.notices)


def test_week_never_says_how_much_is_missing() -> None:
    """Decision 13: only compare; the text never states the gap."""
    result = TABLE.weekly_sum(40, [{"minutos": 30, "vezes_por_semana": 2,
                                    "intensidade": "moderada"}])

    assert "Atinge a referência: não" in result.text
    assert "falta" not in result.text.lower()


def test_light_activity_is_not_counted() -> None:
    """Light activity is reported but not added, with a notice."""
    result = TABLE.weekly_sum(40, [{"minutos": 60, "vezes_por_semana": 5, "intensidade": "leve"}])

    assert "Equivalente em atividade moderada: 0 min" in result.text
    assert any("leves não entram" in notice for notice in result.notices)


def test_pregnant_vigorous_counts_only_if_active_before() -> None:
    """Chapter 7: vigorous counts only for women who were active before pregnancy."""
    week = [{"minutos": 40, "vezes_por_semana": 2, "intensidade": "vigorosa"}]

    not_active = TABLE.weekly_sum(30, week, pregnant=True)
    active = TABLE.weekly_sum(30, week, pregnant=True, active_before_pregnancy=True)

    assert "Equivalente em atividade moderada: 0 min" in not_active.text
    assert "Equivalente em atividade moderada: 160 min" in active.text


def test_minors_are_compared_per_day() -> None:
    """Decision 14: under 18 the comparison is per day (60 min/day for 6-17)."""
    result = TABLE.weekly_sum(15, [{"minutos": 60, "vezes_por_semana": 7,
                                    "intensidade": "moderada"}])

    assert "por dia" in result.text and "cerca de 60 min por dia" in result.text
    assert result.chapter == "Capítulo 3"


def test_invalid_activity_is_rejected() -> None:
    """Unknown intensity or negative minutes make the tool ask again."""
    unknown_level = {"minutos": 30, "vezes_por_semana": 2, "intensidade": "forte"}
    negative = {"minutos": -5, "vezes_por_semana": 2, "intensidade": "leve"}
    assert TABLE.weekly_sum(40, [unknown_level]).ok is False
    assert TABLE.weekly_sum(40, [negative]).ok is False


@pytest.mark.parametrize(("query", "expected"), [
    ("musculação dias na semana Guia de Atividade Física para a População Brasileira",
     "musculação dias na semana"),
    ("recomendação de força segundo o guia", "recomendação de força"),
    ("o que o guia diz sobre asma", "o que diz sobre asma"),
    ("guiar crianças na escola", "guiar crianças na escola"),  # "guiar" is not "guia"
    ("Guia de Atividade Física para a População Brasileira",
     "Guia de Atividade Física para a População Brasileira"),  # nothing else left: keep it
])
def test_search_query_drops_the_guide_name(query: str, expected: str) -> None:
    """The guide's name pulls the search towards the introduction, so it is removed (7.4)."""
    from rag_health.agent.toolbox import clean_query

    assert clean_query(query) == expected
