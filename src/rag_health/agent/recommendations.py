"""Deterministic tools built on the recommendation table validated by the project owner.

The table (data/recommendations.json, decisions 13 and 14 in CLAUDE.md) is the only source of
numbers here: no number is typed in this module. Every result carries the guide pages it came
from, so the agent can cite them, and any approximation is returned as an explicit notice.
"""

# --- Libraries ---
import json
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_TABLE = Path(__file__).parents[3] / "data" / "recommendations.json"
ADULT_AGE = 18  # under this age the recommendation is per day (decision 14)
VIGOROUS_FACTOR_KEY = "vigorous_to_moderate_factor"


@dataclass
class ToolResult:
    """What a tool returns to the agent: facts as text, the pages behind them and notices."""

    name: str  # tool that produced it
    text: str  # facts in Portuguese, ready to be read by the LLM
    pages: list[int]  # guide pages that support the facts
    chapter: str  # guide chapter of the facts
    notices: list[str] = field(default_factory=list)  # shown to the user as they are (code-made)
    ok: bool = True  # False when the tool could not answer (missing or invalid input)


class RecommendationTable:
    """Read-only access to the validated recommendation table."""

    def __init__(self, path: Path = DEFAULT_TABLE) -> None:
        """Load the JSON table once."""
        data = json.loads(path.read_text(encoding="utf-8"))
        self._profiles: list[dict] = data["profiles"]
        self._scale: list[dict] = data["intensity_scale"]
        self._factor: float = data["derived_rules"][VIGOROUS_FACTOR_KEY]
        self._approximation_note: str = data["derived_rules"]["note"]

    # ---------- recomendacao_por_perfil ----------

    def profile_for(self, age: int | None, pregnant: bool = False) -> dict | None:
        """The profile that applies: pregnancy first, then the age range (None if unknown)."""
        if pregnant:
            return self._by_condition("gestante")
        if age is None or age < 0:
            return None
        for profile in self._profiles:
            low, high = profile["age_min"], profile["age_max"]
            upper = high if high is not None else 200  # open-ended last age band
            if profile["condition"] is None and low is not None and low <= age <= upper:
                return profile
        return None

    def recommendation(
        self, age: int | None, pregnant: bool = False, disability: bool = False,
        reduced_mobility: bool = False,
    ) -> ToolResult:
        """Recommendation for a person; disability or reduced mobility adds chapter 8's rules."""
        profile = self.profile_for(age, pregnant)
        if profile is None:
            return ToolResult("recomendacao_por_perfil",
                              "Informe a idade (ou se é gestante) para buscar a recomendação.",
                              [], "", ok=False)
        lines = [f"Perfil: {profile['label']} ({profile['chapter']}).",
                 f"Recomendação: {profile['recommendation']}"]
        lines += [f"Tempo sentado/telas: {item}" for item in profile.get("sedentary", [])]
        lines += [f"Condição: {item}" for item in profile.get("conditions", [])]
        pages = list(profile["pages"])
        chapter = profile["chapter"]
        if disability or reduced_mobility:
            extra = self._by_condition("deficiencia")
            lines.append(f"Para pessoas com deficiência ({extra['chapter']}): "
                         f"{extra['recommendation']}")
            pages += extra["pages"]
            if profile["id"] == "idoso":  # decision 14: chapter 8 rule replaces chapter 5's
                lines.append("Como há mobilidade reduzida ou deficiência, vale a regra do "
                             f"{extra['chapter']}: equilíbrio três ou mais dias na semana.")
            chapter = extra["chapter"]
        return ToolResult("recomendacao_por_perfil", "\n".join(lines),
                          sorted(set(pages)), chapter)

    # ---------- classificar_intensidade ----------

    def classify_effort(self, effort: int) -> ToolResult:
        """Map perceived effort (0 to 10) to the guide's intensity (p. 9), with notices."""
        top = max(level["effort_max"] for level in self._scale)
        pages = sorted({p for level in self._scale for p in level["pages"]})
        if not 0 <= effort <= 10:
            return ToolResult("classificar_intensidade", "O esforço deve ser um número de 0 a 10.",
                              pages, "Capítulo 1", ok=False)
        if effort == 0:
            return ToolResult("classificar_intensidade",
                              "Esforço 0 corresponde a nenhuma atividade física.",
                              pages, "Capítulo 1")
        notices = []
        level = next((lv for lv in self._scale
                      if lv["effort_min"] <= effort <= lv["effort_max"]), None)
        if level is None:  # 9 or 10: above the guide's scale (decision 14)
            level = max(self._scale, key=lambda lv: lv["effort_max"])
            notices.append(f"A escala de esforço do guia vai até {top}; esforço {effort} foi "
                           f"considerado {level['level']}, a intensidade mais próxima.")
        text = (f"Esforço {effort} de 10: intensidade {level['level']} (no guia, "
                f"{level['effort_min']} a {level['effort_max']}). "
                f"Como reconhecer: {level['talk_test']}")
        return ToolResult("classificar_intensidade", text, pages, "Capítulo 1", notices)

    # ---------- somar_semana ----------

    def weekly_sum(
        self, age: int | None, activities: list[dict], pregnant: bool = False,
        active_before_pregnancy: bool = False,
    ) -> ToolResult:
        """Compare the reported week with the recommendation; it never says how much is missing.

        activities: [{"minutos": int, "vezes_por_semana": int,
                      "intensidade": "leve"|"moderada"|"vigorosa"}]
        """
        profile = self.profile_for(age, pregnant)
        if profile is None:
            return ToolResult("somar_semana", "Informe a idade (ou se é gestante) para comparar.",
                              [], "", ok=False)
        totals = {"leve": 0, "moderada": 0, "vigorosa": 0}
        for item in activities:
            minutes, times = int(item.get("minutos", 0)), int(item.get("vezes_por_semana", 0))
            level = item.get("intensidade")
            if minutes < 0 or times < 0 or level not in totals:
                return ToolResult("somar_semana", "Atividade inválida: informe minutos, vezes por "
                                  "semana e intensidade (leve, moderada ou vigorosa).", [], "",
                                  ok=False)
            totals[level] += minutes * times

        reported = (f"Relatado: {totals['moderada']} min de atividade moderada, "
                    f"{totals['vigorosa']} min de vigorosa e {totals['leve']} min de leve "
                    "por semana.")
        notices = []
        if totals["leve"]:
            notices.append("Atividades leves não entram na conta: a recomendação do guia fala em "
                           "atividade moderada e vigorosa.")

        if age is not None and age < ADULT_AGE and not pregnant:
            daily = profile["targets"].get("daily_minutes")
            if daily is None:  # under 6: hours per day of any intensity, not summed here
                text = (f"{reported}\nPara {profile['label'].lower()}, a recomendação é diária: "
                        f"{profile['recommendation']}")
                return ToolResult("somar_semana", text, profile["pages"], profile["chapter"],
                                  notices)
            average = round((totals["moderada"] + totals["vigorosa"]) / 7)
            text = (f"{reported}\nPara {profile['label'].lower()} a recomendação é por dia: "
                    f"{daily} minutos ou mais todos os dias. Média relatada: cerca de {average} "
                    "min por dia.")
            notices.append("A comparação de crianças e jovens é por dia; a média semanal é só uma "
                           "referência.")
            return ToolResult("somar_semana", text, profile["pages"], profile["chapter"], notices)

        target = profile["targets"]["moderate_minutes"]
        vigorous_counts = not pregnant or active_before_pregnancy
        vigorous_as_moderate = self._factor * totals["vigorosa"] if vigorous_counts else 0
        equivalent = totals["moderada"] + vigorous_as_moderate
        if totals["vigorosa"] and vigorous_counts:
            notices.append("Na conta, 1 minuto de atividade vigorosa vale 2 de moderada. É uma "
                           "aproximação: o guia fala em \"combinação equivalente\" sem dar a "
                           "conta.")
        if totals["vigorosa"] and not vigorous_counts:
            notices.append("Na gestação, o guia só considera a atividade vigorosa para quem já era "
                           "ativa antes; por isso ela não entrou na conta.")
        meets = equivalent >= target
        text = (f"{reported}\nRecomendação do guia para {profile['label'].lower()}: "
                f"{profile['recommendation']}\n"
                f"Equivalente em atividade moderada: {int(equivalent)} min por semana; "
                "referência do "
                f"guia: {target} min por semana. Atinge a referência: {'sim' if meets else 'não'}.")
        return ToolResult("somar_semana", text, profile["pages"], profile["chapter"], notices)

    def _by_condition(self, condition: str) -> dict:
        """The profile for a condition ("gestante" or "deficiencia")."""
        return next(p for p in self._profiles if p["condition"] == condition)
