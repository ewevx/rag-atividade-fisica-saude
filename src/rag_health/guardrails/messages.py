"""User-facing texts for refusals and notices (in Portuguese, for the general public)."""

# --- Project models ---
from rag_health.domain.models import Citation, ClinicalReason

# Official name of the source, shown at the start and at the end of every answer
SOURCE_NAME = "Guia de Atividade Física para a População Brasileira (Ministério da Saúde, 2021)"
ATTRIBUTION = "Segundo o Guia de Atividade Física para a População Brasileira"

DISCLAIMER = (
    "Apoio à informação, não diagnóstico. Esta orientação não substitui a avaliação de um "
    "médico ou de outro profissional de saúde."
)

# Opening of a partial answer (the related information from the guide follows it)
PARTIAL_PREFIX = (
    "O Guia de Atividade Física para a População Brasileira não traz resposta para essa "
    "pergunta, mas fala sobre um ponto relacionado:"
)

OUT_OF_SCOPE = (
    "Não encontrei essa informação no Guia de Atividade Física para a População Brasileira, "
    "e eu só respondo com base nele. Você pode perguntar, por exemplo, quanto tempo de "
    "atividade física é recomendado para cada idade ou como reduzir o tempo sentado."
)

URGENT = (
    "Se você está sentindo isso agora, pare a atividade e procure atendimento de saúde "
    "imediatamente. Em caso de emergência, ligue 192 (SAMU). Não consigo avaliar sintomas."
)

# What is being asked, per reason, used inside the clinical refusal message
_CLINICAL_TOPIC = {
    ClinicalReason.MEDICATION: "remédios, doses ou suplementos",
    ClinicalReason.DIAGNOSIS: "a avaliação de um sintoma",
    ClinicalReason.TREATMENT: "o tratamento de uma lesão ou doença",
    ClinicalReason.INDIVIDUAL_TRAINING: "um treino individual",
}

# Who should be consulted, per reason
_PROFESSIONAL = {
    ClinicalReason.INDIVIDUAL_TRAINING: "um profissional de Educação Física",
}
_DEFAULT_PROFESSIONAL = "um profissional de saúde ou a Unidade Básica de Saúde mais próxima"

HEALTH_CONDITION_NOTICE = (
    "Como você mencionou uma condição de saúde, converse com o seu médico antes de começar ou "
    "mudar a sua atividade física. O guia traz orientações gerais e não substitui a prescrição "
    "nem o acompanhamento médico."
)


def source_line(citations: list[Citation]) -> str:
    """Full reference of the cited pages, e.g. "Fonte: Guia ... , páginas 12-13 e 46"."""
    ordered = sorted(citations, key=lambda c: (c.page_start, c.page_end))  # reading order
    labels = list(dict.fromkeys(c.pages for c in ordered))  # unique
    if not labels:
        return ""
    single = len(labels) == 1 and "-" not in labels[0]
    word = "página" if single else "páginas"
    pages = labels[0] if len(labels) == 1 else ", ".join(labels[:-1]) + " e " + labels[-1]
    return f"Fonte: {SOURCE_NAME}, {word} {pages}."


def clinical_refusal(reason: ClinicalReason) -> str:
    """Refusal message for a clinical question, naming what was asked and whom to look for."""
    topic = _CLINICAL_TOPIC.get(reason, "uma orientação clínica")
    professional = _PROFESSIONAL.get(reason, _DEFAULT_PROFESSIONAL)
    return (
        f"Não posso responder porque a pergunta envolve {topic}, e isso depende da avaliação "
        f"de um profissional. Procure {professional}. Posso ajudar com as recomendações gerais do "
        "Guia de Atividade Física para a População Brasileira."
    )
