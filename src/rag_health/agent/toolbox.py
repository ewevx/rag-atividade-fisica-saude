"""The agent's tools: their specs for the LLM and how each call is executed.

Tools (decision 13): buscar_no_guia (the RAG search), recomendacao_por_perfil,
classificar_intensidade and somar_semana (deterministic, from the validated table).
"""

# --- Libraries ---
import json
import re  # re: removes the guide's name from search queries

# --- Project code ---
from rag_health.agent.recommendations import RecommendationTable, ToolResult
from rag_health.domain.models import RetrievedChunk
from rag_health.domain.protocols import PassageFilter, Retriever
from rag_health.ingestion.guide_config import GUIDE_DOCUMENT

# JSON-schema specs sent to the LLM (names and descriptions in Portuguese: the model reads them).
# Optional fields accept null: the model sends "idade": null when the age is unknown, and Groq
# rejects the whole call (HTTP 400) if the schema does not allow it.
TOOL_SPECS = [
    {"type": "function", "function": {
        "name": "buscar_no_guia",
        "description": f"Busca trechos do {GUIDE_DOCUMENT}. "
                       "Use para conceitos, benefícios, cuidados, exemplos de atividades e "
                       "qualquer pergunta que as outras ferramentas não cobrem.",
        "parameters": {"type": "object", "properties": {
            "consulta": {"type": "string", "description": "A pergunta ou o tema a buscar."}},
            "required": ["consulta"]}}},
    {"type": "function", "function": {
        "name": "recomendacao_por_perfil",
        "description": "Recomendação de tempo de atividade física do guia para uma idade, para "
                       "gestantes ou para pessoas com deficiência ou mobilidade reduzida.",
        "parameters": {"type": "object", "properties": {
            "idade": {"type": ["integer", "null"], "description": "Idade em anos (0 para bebês)."},
            "gestante": {"type": ["boolean", "null"]},
            "deficiencia": {"type": ["boolean", "null"]},
            "mobilidade_reduzida": {"type": ["boolean", "null"]}},
            "required": []}}},
    {"type": "function", "function": {
        "name": "classificar_intensidade",
        "description": "Classifica a intensidade (leve, moderada, vigorosa) pela percepção de "
                       "esforço de 0 a 10, segundo o guia.",
        "parameters": {"type": "object", "properties": {
            "esforco": {"type": "integer", "description": "Percepção de esforço de 0 a 10."}},
            "required": ["esforco"]}}},
    {"type": "function", "function": {
        "name": "somar_semana",
        "description": "Soma as atividades físicas que a pessoa relatou na semana e compara com "
                       "a recomendação do guia para a idade dela.",
        "parameters": {"type": "object", "properties": {
            "idade": {"type": ["integer", "null"]},
            "gestante": {"type": ["boolean", "null"]},
            "ja_era_ativa_antes_da_gestacao": {"type": ["boolean", "null"]},
            "atividades": {"type": "array", "items": {"type": "object", "properties": {
                "minutos": {"type": "integer"},
                "vezes_por_semana": {"type": "integer"},
                "intensidade": {"type": "string", "enum": ["leve", "moderada", "vigorosa"]}},
                "required": ["minutos", "vezes_por_semana", "intensidade"]}}},
            "required": ["atividades"]}}},
]

MAX_PASSAGES = 4  # passages returned by buscar_no_guia (same as the fixed RAG)


class Toolbox:
    """Runs the agent's tool calls and remembers the passages the search retrieved."""

    def __init__(
        self, table: RecommendationTable, retriever: Retriever, passage_filter: PassageFilter,
        relevance_threshold: float, related_floor: float,
    ) -> None:
        """Receive the table, the search pieces and the score limits (decisions 10 and 12)."""
        self._table = table
        self._retriever = retriever
        self._filter = passage_filter
        self._threshold = relevance_threshold
        self._floor = related_floor
        self.retrieved: list[RetrievedChunk] = []  # every passage searched in this question

    @property
    def specs(self) -> list[dict]:
        """Tool specs for the LLM."""
        return TOOL_SPECS

    def run(self, name: str, raw_arguments: str | dict | None) -> list[ToolResult]:
        """Execute one tool call; bad names or arguments become a failed result, not an error."""
        try:
            if isinstance(raw_arguments, str):
                args = json.loads(raw_arguments)
            else:
                args = raw_arguments or {}
        except json.JSONDecodeError:
            return [ToolResult(name, "Argumentos inválidos.", [], "", ok=False)]
        if name == "buscar_no_guia":
            return self._search(str(args.get("consulta", "")))
        if name == "recomendacao_por_perfil":
            return [self._table.recommendation(
                _int_or_none(args.get("idade")), bool(args.get("gestante")),
                bool(args.get("deficiencia")), bool(args.get("mobilidade_reduzida")))]
        if name == "classificar_intensidade":
            effort = _int_or_none(args.get("esforco"))
            if effort is None:
                return [ToolResult(name, "Informe o esforço de 0 a 10.", [], "", ok=False)]
            return [self._table.classify_effort(effort)]
        if name == "somar_semana":
            return [self._table.weekly_sum(
                _int_or_none(args.get("idade")), list(args.get("atividades") or []),
                bool(args.get("gestante")), bool(args.get("ja_era_ativa_antes_da_gestacao")))]
        return [ToolResult(name, f"Ferramenta desconhecida: {name}.", [], "", ok=False)]

    def _search(self, query: str) -> list[ToolResult]:
        """RAG search with the same score limits as the fixed pipeline; one result per passage."""
        query = clean_query(query)
        hits = self._retriever.retrieve(query)
        self.retrieved.extend(hits)
        if not hits or hits[0].score < self._floor:
            return [ToolResult("buscar_no_guia", "Nenhum trecho do guia trata desse assunto.",
                               [], "", ok=False)]
        weak = hits[0].score < self._threshold
        results = []
        for hit in self._filter.apply(query, hits)[:MAX_PASSAGES]:
            chunk = hit.chunk
            warning = (" (trecho pouco parecido com a pergunta; pode não responder a ela)"
                       if weak else "")
            results.append(ToolResult(
                "buscar_no_guia", f"{chunk.chapter} | {chunk.section}{warning}\n{chunk.text}",
                list(range(chunk.page_start, chunk.page_end + 1)), chunk.chapter))
        return results


def _int_or_none(value: object) -> int | None:
    """Convert a tool argument to int, or None when missing or not a number."""
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


# The model often adds the guide's name to its searches ("... Guia de Atividade Física para a
# População Brasileira"). Every passage comes from the guide, so the name adds nothing and pulls
# the search towards the introduction: measured on 25 questions, it made the right passage rank
# lower in 11 (step 7.4, eval/results/dev74_2026-12-05.md).
_GUIDE_NAME = re.compile(
    r"\b(?:(?:segundo|conforme|de acordo com)\s+)?(?:(?:o|do|no|pelo)\s+)?"
    r"(?:" + re.escape(GUIDE_DOCUMENT) + r"|guia\b)",
    re.IGNORECASE,
)


def clean_query(query: str) -> str:
    """Remove the guide's name from a search query; keep the query if nothing else is left."""
    cleaned = " ".join(_GUIDE_NAME.sub(" ", query).split())
    return cleaned or query
