"""Prompt sent to the LLM. The instructions are in Portuguese because the answers are."""

# --- Project models ---
from rag_health.domain.models import RetrievedChunk
from rag_health.ingestion.guide_config import GUIDE_DOCUMENT

# Exact text the model must return when the passages do not answer the question
NO_ANSWER_TOKEN = "SEM_RESPOSTA"
# Prefix the model must use when it can only give related information (partial answer)
PARTIAL_TOKEN = "PARCIAL:"

SYSTEM_PROMPT = f"""Você responde perguntas sobre atividade física para o público geral, usando \
SOMENTE os trechos do {GUIDE_DOCUMENT} que vêm na mensagem.

Regras:
1. Use apenas o que está nos trechos. Não use conhecimento próprio, nem para completar.
2. Depois de cada informação, cite o número do trecho entre colchetes, por exemplo: [1].
3. Se a pergunta fala de um público (criança, adolescente, adulto, idoso, gestante, pessoa com \
deficiência), use e cite só trechos do capítulo desse público. Se não fala de público, responda \
para adultos e diga isso.
4. Se os trechos não respondem à pergunta:
   a) se algum trecho traz uma informação diretamente ligada ao MESMO tema da pergunta, escreva \
{PARTIAL_TOKEN} e, em seguida, só essa informação, com a citação (sem fingir que ela responde à \
pergunta e sem a frase de abertura do item 5);
   b) se não, responda exatamente: {NO_ANSWER_TOKEN}
5. Escreva em português simples, com frases curtas e sem termos técnicos. No máximo 5 frases.
Comece a resposta com "Segundo o {GUIDE_DOCUMENT}," e \
apresente tudo como recomendação do guia, nunca como opinião sua.
6. Não dê diagnóstico, remédio, dose, tratamento nem treino individual.
7. Não afirme mais do que os trechos dizem. Não diga que a pessoa "pode" ou "deve" fazer algo se \
o trecho não diz isso. Sobre remédios, só repita a informação do trecho, sem mandar usar."""


def format_context(context: list[RetrievedChunk]) -> str:
    """Number the passages [1], [2]... with their chapter, section and pages."""
    blocks = []
    for number, hit in enumerate(context, start=1):
        chunk = hit.chunk
        blocks.append(
            f"[{number}] {chunk.chapter} | {chunk.section} | páginas {chunk.pages}\n{chunk.text}"
        )
    return "\n\n".join(blocks)


# Added when the question mentions a personal health condition (e.g. asthma, pregnancy)
HEALTH_CONDITION_RULE = f"""8. A pessoa mencionou uma condição de saúde. Relate o que os trechos \
dizem sobre pessoas com essa condição, inclusive quando o trecho diz que elas podem participar de \
alguma atividade. Não dê liberação individual além do que o trecho diz e não diga que ela não \
pode se o trecho não disser isso. Se a pergunta cita uma atividade que os trechos não nomeiam \
(por exemplo, jogar bola ou musculação), mas os trechos orientam quem tem essa condição a \
praticar atividade física em geral, responda com essas orientações e diga que o guia fala de \
atividade física em geral. Não diga que essa atividade pode ou não pode ser feita. Nesse caso, \
não responda {NO_ANSWER_TOKEN}."""


# Added when the best passage scored below the relevance threshold (weak match)
WEAK_MATCH_RULE = f"""9. ATENÇÃO: a busca encontrou trechos pouco parecidos com a pergunta; \
eles podem não responder a ela.
- Se algum trecho responde diretamente à pergunta, responda normalmente (itens 1 a 7).
- Se nenhum responde, mas algum fala do mesmo assunto, escreva {PARTIAL_TOKEN} e só o que o \
trecho diz sobre esse assunto, com a citação, sem a frase de abertura do item 5. Exemplo: \
pergunta "Quantos litros de água devo beber?" e um trecho diz "beba água antes, durante e após a \
atividade" -> "{PARTIAL_TOKEN} o guia orienta beber água antes, durante e após a atividade \
física [1]."
- Se o assunto da pergunta não aparece em nenhum trecho, responda só {NO_ANSWER_TOKEN}."""


def build_messages(
    question: str,
    context: list[RetrievedChunk],
    health_condition: bool = False,
    weak_match: bool = False,
) -> list[dict[str, str]]:
    """System instructions plus a user message holding the passages and the question."""
    system = SYSTEM_PROMPT
    if health_condition:
        system += "\n" + HEALTH_CONDITION_RULE
    if weak_match:
        system += "\n" + WEAK_MATCH_RULE
    user = f"Trechos do guia:\n\n{format_context(context)}\n\nPergunta: {question}"
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]
