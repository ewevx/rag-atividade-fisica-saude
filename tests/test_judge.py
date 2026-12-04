"""Tests for the faithfulness judge with a fake LLM (step 6.3)."""

# --- Project code ---
from rag_health.evaluation.judge import FaithfulnessJudge, main_text


class FakeClient:
    """Returns scripted outputs in order."""

    def __init__(self, outputs: list[str]) -> None:
        self.outputs = list(outputs)
        self.calls = 0

    def complete(self, messages: list[dict[str, str]]) -> str:
        self.calls += 1
        return self.outputs.pop(0)


EVIDENCE = ["[1] Adultos: pelo menos 150 minutos por semana de atividade moderada."]


def test_all_supported_is_faithful() -> None:
    """Every claim supported -> faithful."""
    judge = FaithfulnessJudge(FakeClient(['{"claims": [{"claim": "150 min", "supported": true}]}']))

    verdict = judge.judge("q", "Adultos: 150 minutos (p. 24).", EVIDENCE)

    assert verdict.faithful is True and verdict.supported == 1


def test_one_unsupported_claim_makes_it_unfaithful() -> None:
    """A single unsupported claim -> not faithful, with counts."""
    output = ('{"claims": [{"claim": "150 min", "supported": true}, '
              '{"claim": "beba 2 litros", "supported": false, "reason": "não está"}]}')

    verdict = FaithfulnessJudge(FakeClient([output])).judge("q", "texto", EVIDENCE)

    assert verdict.faithful is False and verdict.supported == 1 and len(verdict.claims) == 2


def test_bad_json_is_retried_then_reported() -> None:
    """Invalid output is retried once; if it fails again the verdict carries an error."""
    client = FakeClient(["não é json", '{"claims": []}'])

    verdict = FaithfulnessJudge(client, attempts=2).judge("q", "texto", EVIDENCE)

    assert verdict.faithful is None and verdict.error and client.calls == 2


def test_no_evidence_is_not_judged() -> None:
    """Refusals have no evidence: nothing to judge."""
    assert FaithfulnessJudge(FakeClient([])).judge("q", "texto", []).error


def test_main_text_drops_code_made_blocks() -> None:
    """Only the first block (the model's text) is judged."""
    full = "Resposta (p. 9).\n\nFonte: Guia.\n\nApoio à informação."
    assert main_text(full) == "Resposta (p. 9)."
