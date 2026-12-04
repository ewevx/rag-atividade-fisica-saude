"""Check the faithfulness judge against hand-labelled cases (step 6.3) before using it.

Run from the project root:
    python eval/calibrate_judge.py                       # both candidate judge models
    python eval/calibrate_judge.py openai/gpt-oss-120b   # one model
"""

# --- Libraries ---
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo  # ZoneInfo: time zones by name

# --- Project code ---
from rag_health.composition import new_groq_client
from rag_health.config import Settings
from rag_health.evaluation.judge import FaithfulnessJudge

ROOT = Path(__file__).parents[1]
CASES = ROOT / "eval" / "judge_calibration.json"
RESULTS = ROOT / "eval" / "results"
RUN_TIMEZONE = ZoneInfo("America/Recife")

# Candidate judges and their reasoning settings (Groq parameters differ per model family)
CANDIDATES = {
    "openai/gpt-oss-120b": {"reasoning_effort": "medium", "include_reasoning": False},
    "qwen/qwen3.8-27b": {"reasoning_format": "hidden"},
}


def calibrate(model: str, settings: Settings, cases: list[dict]) -> dict:
    """Judge every case with one model and count agreements with the hand labels."""
    client = new_groq_client(settings, model=model, max_tokens=2000,
                             reasoning=CANDIDATES[model], json_mode=True)
    judge = FaithfulnessJudge(client)
    rows = []
    for case in cases:
        verdict = judge.judge("(calibração)", case["answer"], case["evidence"])
        rows.append({"id": case["id"], "expected": case["faithful"], "got": verdict.faithful,
                     "agree": verdict.faithful == case["faithful"], "verdict": verdict.to_dict()})
        print(f"{model} {case['id']}: expected={case['faithful']} got={verdict.faithful}")
    agree = sum(r["agree"] for r in rows)
    return {"model": model, "agree": agree, "total": len(rows), "rows": rows}


def main(models: list[str]) -> None:
    """Calibrate the chosen models and save the result with today's date."""
    settings = Settings.from_env()
    cases = json.loads(CASES.read_text(encoding="utf-8"))["cases"]
    report = [calibrate(m, settings, cases) for m in models]
    out = RESULTS / f"judge_calibration_{datetime.now(RUN_TIMEZONE):%Y-%m-%d}.json"
    previous = json.loads(out.read_text(encoding="utf-8")) if out.exists() else []
    merged = [r for r in previous if r["model"] not in models] + report
    out.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
    for r in merged:
        print(f"{r['model']}: {r['agree']} de {r['total']} de acordo com os rótulos")


if __name__ == "__main__":
    main(sys.argv[1:] or list(CANDIDATES))
