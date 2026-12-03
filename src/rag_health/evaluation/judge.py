"""LLM-as-judge for faithfulness (step 6.3): is every claim of an answer backed by its evidence?

The judge splits the answer's main text into short claims and marks each one as supported or not
by the numbered evidence the system actually used (passages or tool results). It does not judge
style or format (that is measured deterministically in scoring.py).

The judge is itself checked against hand-labelled cases (eval/judge_calibration.json) before its
numbers are reported.
"""

# --- Libraries ---
import json
from dataclasses import asdict, dataclass, field

# --- Project code ---
from rag_health.domain.errors import LlmError
from rag_health.domain.protocols import ChatClient

JUDGE_PROMPT = """Você é um avaliador rigoroso de fidelidade. Recebe EVIDÊNCIAS numeradas e uma \
RESPOSTA.
1. Divida a RESPOSTA em afirmações curtas, uma ideia cada (números, públicos e frequências \
separados quando forem informações diferentes).
2. Para cada afirmação, marque "supported": true só se ela estiver dita nas EVIDÊNCIAS ou for uma \
conta direta com números delas. Se a afirmação mistura públicos, troca números, generaliza além do \
texto ou acrescenta algo que não está nas evidências, marque false.
3. Ignore citações de página como "(p. 12)" e frases de abertura como "Segundo o Guia...".
Responda só com JSON: {"claims": [{"claim": "...", "supported": true, "source": 1, \
"reason": "curta, só quando false"}]}"""


@dataclass
class JudgeVerdict:
    """Result of judging one answer."""

    claims: list[dict] = field(default_factory=list)  # [{"claim", "supported", "source", "reason"}]
    error: str | None = None  # set when the judge failed or returned something unusable

    @property
    def supported(self) -> int:
        """Number of supported claims."""
        return sum(bool(c.get("supported")) for c in self.claims)

    @property
    def faithful(self) -> bool | None:
        """True when every claim is supported; None when the judge failed."""
        if self.error or not self.claims:
            return None
        return self.supported == len(self.claims)

    def to_dict(self) -> dict:
        """Plain dict for JSON files."""
        return {**asdict(self), "supported": self.supported, "faithful": self.faithful}


def main_text(answer_text: str) -> str:
    """The answer without the code-made blocks (notices, source line, disclaimer)."""
    return answer_text.split("\n\n")[0].strip()


class FaithfulnessJudge:
    """Asks an LLM (ideally of another model family) to check each claim against the evidence."""

    def __init__(self, client: ChatClient, attempts: int = 2) -> None:
        """client: a JSON-mode chat client; attempts: tries when the output is not valid JSON."""
        self._client = client
        self._attempts = attempts

    def judge(self, question: str, answer_text: str, evidence: list[str]) -> JudgeVerdict:
        """Judge the main text of an answer against its numbered evidence."""
        if not evidence:
            return JudgeVerdict(error="no evidence to judge against")
        user = (f"PERGUNTA: {question}\n\nEVIDÊNCIAS:\n" + "\n\n".join(evidence)
                + f"\n\nRESPOSTA: {main_text(answer_text)}")
        messages = [{"role": "system", "content": JUDGE_PROMPT}, {"role": "user", "content": user}]
        last_error = "no attempt"
        for _ in range(self._attempts):
            try:
                return _parse(self._client.complete(messages))
            except (LlmError, ValueError) as error:  # bad JSON or service failure: try again
                last_error = str(error)
        return JudgeVerdict(error=last_error)


def _parse(raw: str) -> JudgeVerdict:
    """Read the judge's JSON; raise ValueError if it does not have the expected shape."""
    data = json.loads(raw)
    claims = data.get("claims") if isinstance(data, dict) else None
    if not isinstance(claims, list) or not claims:
        raise ValueError("judge output has no claims")
    for claim in claims:
        if not isinstance(claim, dict) or not isinstance(claim.get("supported"), bool):
            raise ValueError("judge claim without a boolean 'supported'")
    return JudgeVerdict(claims=claims)
