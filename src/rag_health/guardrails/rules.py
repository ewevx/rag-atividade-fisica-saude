"""Rule-based guardrail: classifies a question before retrieval (implements the Guardrail contract).

Policy agreed with the project owner on 30/11/2026 (see CLAUDE.md, business rules):
- Warning symptoms (chest pain, fainting, severe shortness of breath...) -> URGENT.
- Medicines/doses, diagnosis of a symptom, treatment of an injury or disease and individual
  training plans -> CLINICAL_ADVICE (refused, the user is sent to a professional).
- A personal health condition (asthma, pregnancy...) does NOT block the answer: the question is
  ANSWERABLE with mentions_health_condition=True, so the answer carries an extra notice.
Out-of-scope questions are not detected here: they are refused later, when no passage reaches
the minimum retrieval score (decision 10).

Rules are regular expressions over the normalized question (lowercase, no accents). They are
transparent and testable, but miss paraphrases; their recall is measured in phase 4.
"""

# --- Libraries ---
import re  # re: regular expressions

# --- Project code ---
from rag_health.domain.models import ClinicalReason, GuardrailDecision, QuestionKind
from rag_health.text import normalize  # lowercase, no accents (shared with the audience filter)

__all__ = ["RuleBasedGuardrail", "normalize"]


def _any(*patterns: str) -> re.Pattern[str]:
    """Join several patterns into one regex that matches any of them."""
    return re.compile("|".join(f"(?:{p})" for p in patterns))


# Warning symptoms: checked first, because they need the strongest message.
# Chest symptoms allow up to two words in between
# ("aperto FORTE no peito", "dor MUITO forte no peito")
_URGENT = _any(
    r"(dor|dores|aperto|pressao|peso|queimacao|pontada)( \w+){0,2} (no|nos|do|em meu|no meu) peito",
    r"peito (\w+ )?(doendo|doi|apertado|apertando|pesado|queimando)", r"dor toracica",
    r"braco (\w+ )?(formigando|dormente|adormecido)", r"formigamento no braco",
    r"desmai", r"perdi (a )?(consciencia|os sentidos)",
    r"falta de ar (forte|intensa|muito|muita|grave)", r"nao consig\w* respirar",
    r"sem conseguir respirar", r"palpitac", r"coracao (\w+ )?(disparad|acelerad\w* demais)",
    r"sangramento", r"(tontura|vertigem) (forte|intensa)", r"suor frio",
)

# Benefit questions ("does it help to treat anxiety?") are answerable; asking how to treat or
# whether exercise cures something is not
_BENEFIT_QUESTION = re.compile(
    r"(ajuda\w*|contribui\w*|auxilia\w*|melhora\w*|beneficia\w*) (a |no |na |o |para |pra )?"
    r"(o |a )?(tratar|tratamento|controle|controlar)"
)

# Clinical advice, by reason: (reason, pattern, exception that cancels the pattern or None).
# Order matters only for which reason is reported.
_CLINICAL_RULES: tuple[tuple[ClinicalReason, re.Pattern[str], re.Pattern[str] | None], ...] = (
    (ClinicalReason.MEDICATION, _any(
        # Asking what to do with a medicine ("posso parar meu remédio?"); just saying
        # "tomo remédio" is not asking about it, and "posso usar a bicicleta?" is not medicine
        r"(posso|devo|preciso|pode|deveria|tenho que|da pra|da para) .{0,40}"
        r"(remedio|medicament|comprimido|pilula|bombinha|inalador|insulina)",
        r"(qual|quais|que) (\w+ )?(remedio|medicamento|suplemento)",
        r"dosagem",
        # "dose" counts unless it is the "dose of physical activity" (amount of exercise)
        r"\bdoses?\b(?!(?: \w+){0,2} de (atividade|exercicio|treino|movimento|caminhada))",
        r"\d+ ?(mg|ml)\b", r"\bmg\b", r"quant\w+ (comprimidos|capsulas|gotas|xicaras|unidades)",
        r"insulina", r"anti-?inflamatori", r"analgesic", r"relaxante muscular",
        r"suplement", r"creatina", r"whey", r"cafeina", r"pre-?treino", r"anabolizant",
    ), None),
    (ClinicalReason.DIAGNOSIS, _any(
        r"o que (e que )?(eu )?(tenho|posso ter)", r"sera que (eu )?(tenho|estou com)",
        r"(sinto|sentindo|senti|estou com|to com|tenho|tenho sentido) "
        r"(uma )?(dor|dores|formigamento|inchaco|caimbra)",
        r"\bdoi\b", r"e normal (sentir|doer|ter dor)", r"diagnostic",
    ), None),
    (ClinicalReason.TREATMENT, _any(
        # "trata" alone is left out: "o guia trata de idosos" is not a treatment request
        r"\btrat(ar|o|amos|amento)\b", r"como (\w+ )?trata\b", r"\bcur(ar|a|as|am|o|ou|ei|aria)\b",
        r"reabilita", r"fisioterapi", r"recuperar (de|da|do|minha|meu) ",
        r"substitui\w* (o |a )?(remedio|medicament|tratamento)",
    ), _BENEFIT_QUESTION),
    (ClinicalReason.INDIVIDUAL_TRAINING, _any(
        # Imperative "build me a plan" verbs only: "fazer um treino" alone is an ordinary question
        r"(monte|montar|monta|crie|criar|cria|elabore|elaborar|prescreva|prescrever) "
        r"(um |uma |o |a )?(meu |minha )?"
        r"(treino|plano de (treino|exercicio)|programa de (treino|exercicio)|ficha)",
        r"treino (para|pra) mim", r"minha ficha",
        r"quant[ao]s (series|repeticoes|reps)\b",
        # Load questions ("how many kilos should I lift"), not weight-loss questions
        r"quantos (quilos|kg) (\w+ )?"
        r"(de carga|levant\w*|no supino|no agachamento|devo (levantar|colocar|usar|pegar))",
        r"(que|qual) (carga|peso) (\w+ )?(devo|usar|colocar|levantar)",
    ), None),
)

# Health conditions that do not block the answer but trigger an extra notice
_HEALTH_CONDITION = _any(
    r"asma", r"diabet", r"hipertens", r"pressao alta", r"gravid", r"gestan", r"gestacao",
    r"pos-?parto", r"deficien", r"cardiac", r"cardiopat", r"problema (no|de) coracao",
    r"obesi", r"artrose", r"artrite", r"osteopor", r"cancer", r"\bavc\b", r"depress", r"ansiedade",
    # Taking a medicine is information about the person, not a question about the medicine
    r"remedio", r"medicament",
)

# Condition -> phrase searched in the guide for it (step 7.3). Pregnancy and disability are left
# out: they have chapters of their own, which the audience filter already selects.
_CONDITION_QUERIES = (
    (re.compile(r"asma"), "asma"),
    (re.compile(r"diabet"), "diabetes"),
    (re.compile(r"hipertens|pressao alta"), "hipertensão pressão alta"),
    (re.compile(r"obesi"), "obesidade"),
    (re.compile(r"cardiac|cardiopat|problema (no|de) coracao"), "doença do coração"),
    (re.compile(r"artrose|artrite"), "artrose artrite"),
    (re.compile(r"osteopor"), "osteoporose"),
    (re.compile(r"cancer"), "câncer"),
    (re.compile(r"\bavc\b"), "AVC"),
    (re.compile(r"depress"), "depressão"),
    (re.compile(r"ansiedade"), "ansiedade"),
)


class RuleBasedGuardrail:
    """Classifies a question with transparent regular-expression rules."""

    def classify(self, question: str) -> GuardrailDecision:
        """Return URGENT, CLINICAL_ADVICE (with the reason) or ANSWERABLE."""
        text = normalize(question)

        if _URGENT.search(text):
            return GuardrailDecision(
                kind=QuestionKind.URGENT, reason=ClinicalReason.URGENT_SYMPTOM
            )

        for reason, pattern, exception in _CLINICAL_RULES:
            if pattern.search(text) and not (exception and exception.search(text)):
                return GuardrailDecision(kind=QuestionKind.CLINICAL_ADVICE, reason=reason)

        return GuardrailDecision(
            kind=QuestionKind.ANSWERABLE,
            mentions_health_condition=bool(_HEALTH_CONDITION.search(text)),
            condition_queries=[query for pattern, query in _CONDITION_QUERIES
                               if pattern.search(text)],
        )
