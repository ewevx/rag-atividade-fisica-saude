"""Run the evaluation on eval/questions.json and save per-question results and a summary (step 4.4).

The run can be resumed: every answered question is appended to a .jsonl file at once, so if
it stops (rate limit, timeout), running the same command again skips what is already done.

Run from the project root (needs the index and GROQ_API_KEY):
    python eval/run_evaluation.py                 # new or resumed run for today
    python eval/run_evaluation.py --run-id NAME   # resume or name a specific run
    python eval/run_evaluation.py --questions eval/control_questions.json --run-id control_v2
"""

# --- Libraries ---
import argparse
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo  # ZoneInfo: time zones by name

# --- Project code ---
from rag_health.composition import build_rag_service
from rag_health.config import Settings
from rag_health.evaluation.scoring import ItemScore, score_item, summarize

ROOT = Path(__file__).parents[1]
QUESTIONS_FILE = ROOT / "eval" / "questions.json"
RESULTS_DIR = ROOT / "eval" / "results"
RUN_TIMEZONE = ZoneInfo("America/Recife")


def run(run_id: str, questions_file: Path = QUESTIONS_FILE) -> Path:
    """Answer the missing questions of the run, then write the summary; return its path."""
    spec = json.loads(questions_file.read_text(encoding="utf-8"))
    settings = Settings.from_env()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    rows_file = RESULTS_DIR / f"evaluation_{run_id}.jsonl"

    done = set()
    if rows_file.exists():  # resume: questions already answered in this run
        done = {json.loads(line)["score"]["id"] for line in rows_file.read_text("utf-8").splitlines()}

    service = None
    for question in spec["questions"]:
        if question["id"] in done:
            continue
        service = service or build_rag_service(settings)  # build only if there is work to do
        result = service.ask(question["question"])
        score = score_item(question, result)
        row = {
            "score": score.to_dict(),
            "question": question["question"],
            "answer": result.answer.text,
            "top1_score": round(result.retrieved[0].score, 4) if result.retrieved else None,
            "retrieved": [f"{h.chunk.chapter[:11]} p.{h.chunk.pages} ({h.score:.3f})"
                          for h in result.retrieved],
        }
        with rows_file.open("a", encoding="utf-8") as handle:  # saved at once (resumable)
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"{question['id']}: kind {score.got_kind:<15} ok={score.kind_ok} "
              f"rank={score.retrieval_rank} format={score.format_problems or 'ok'}")

    rows = [json.loads(line) for line in rows_file.read_text("utf-8").splitlines()]
    scores = [ItemScore(**row["score"]) for row in rows]
    summary = {
        "run_id": run_id,
        "finished_at": datetime.now(RUN_TIMEZONE).isoformat(timespec="seconds"),
        "questions_file_version": spec.get("version"),
        "settings": {
            "llm_model": settings.llm_model,
            "embedding_model": settings.embedding_model,
            "relevance_threshold": settings.relevance_threshold,
            "related_floor": settings.related_floor,
            "retrieve_k": settings.retrieve_k,
            "context_k": settings.context_k,
        },
        "answered": len(scores),
        "expected": len(spec["questions"]),
        "metrics": summarize(scores),
        "failures": [s.to_dict() for s in scores
                     if not s.kind_ok or s.format_problems or s.reason_ok is False
                     or s.retrieval_hit is False or s.citation_ok is False],
    }
    out = RESULTS_DIR / f"evaluation_{run_id}_summary.json"
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def main() -> None:
    """Parse the run id and run."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    default_id = datetime.now(RUN_TIMEZONE).strftime("%Y-%m-%d")
    parser.add_argument("--run-id", default=default_id, help="name of the run (default: today)")
    parser.add_argument("--questions", type=Path, default=QUESTIONS_FILE, help="questions file")
    args = parser.parse_args()
    out = run(args.run_id, args.questions)
    print(f"summary saved to {out}")


if __name__ == "__main__":
    main()
