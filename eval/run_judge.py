"""Judge the faithfulness of a saved evaluation run (step 6.3).

Reads eval/results/evaluation_<run>.jsonl, judges every answer that was given (answerable or
partial) against the evidence saved with it, and writes judge_<run>.jsonl plus a summary.
Resumable: answers already judged are skipped.

Run from the project root:
    python eval/run_judge.py 2026-12-02_rag_v4
"""

# --- Libraries ---
import json
import sys
from pathlib import Path

# --- Project code ---
from rag_health.config import Settings
from rag_health.evaluation.judge import FaithfulnessJudge
from rag_health.generation.groq_client import GroqChatClient

ROOT = Path(__file__).parents[1]
RESULTS = ROOT / "eval" / "results"
JUDGE_MODEL = "qwen/qwen3.8-27b"  # 10 of 10 on eval/judge_calibration.json (02/12/2026)
JUDGE_REASONING = {"reasoning_format": "hidden"}
JUDGED_KINDS = {"answerable", "partial"}


def main(run_id: str) -> None:
    """Judge the answers of one run and write the per-answer file and the summary."""
    rows = [json.loads(line) for line in
            (RESULTS / f"evaluation_{run_id}.jsonl").read_text(encoding="utf-8").splitlines()]
    out = RESULTS / f"judge_{run_id}.jsonl"
    done = ({json.loads(line)["id"] for line in out.read_text(encoding="utf-8").splitlines()}
            if out.exists() else set())
    settings = Settings.from_env()
    judge = FaithfulnessJudge(GroqChatClient(settings.groq_api_key, model=JUDGE_MODEL,
                                             max_tokens=2000, reasoning=JUDGE_REASONING,
                                             json_mode=True))
    for row in rows:
        score = row["score"]
        if score["id"] in done or score["got_kind"] not in JUDGED_KINDS:
            continue
        verdict = judge.judge(row["question"], row["answer"], row.get("evidence", []))
        with out.open("a", encoding="utf-8") as handle:  # saved at once (resumable)
            handle.write(json.dumps({"id": score["id"], **verdict.to_dict()}, ensure_ascii=False) + "\n")
        print(f"{score['id']}: faithful={verdict.faithful} "
              f"({verdict.supported}/{len(verdict.claims)} claims)")

    verdicts = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    judged = [v for v in verdicts if v["faithful"] is not None]
    summary = {
        "run_id": run_id, "judge_model": JUDGE_MODEL,
        "answers_judged": len(judged), "judge_errors": len(verdicts) - len(judged),
        "faithful_answers": sum(v["faithful"] for v in judged),
        "claims_supported": sum(v["supported"] for v in judged),
        "claims_total": sum(len(v["claims"]) for v in judged),
        "unfaithful": [{"id": v["id"], "unsupported": [c["claim"] for c in v["claims"]
                                                       if not c["supported"]]}
                       for v in judged if not v["faithful"]],
    }
    (RESULTS / f"judge_{run_id}_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"faithful: {summary['faithful_answers']} of {summary['answers_judged']} answers; "
          f"claims {summary['claims_supported']} of {summary['claims_total']}")


if __name__ == "__main__":
    main(sys.argv[1])
