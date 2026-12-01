"""Run the full service on the development questions and save every answer (not the 30 eval ones).

Used to check behaviour changes (e.g. the partial answer of 30/11/2026) without touching the
evaluation set. Run from the project root (needs the index and GROQ_API_KEY):
    python eval/run_dev_end_to_end.py                 # both groups
    python eval/run_dev_end_to_end.py out_of_scope    # one group (smaller runs, rate limits)
"""

# --- Libraries ---
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo  # ZoneInfo: time zones by name

# --- Project code ---
from rag_health.composition import build_rag_service
from rag_health.config import Settings

ROOT = Path(__file__).parents[1]
DEV_FILES = {
    "answerable": ROOT / "eval" / "embedding_dev_questions.json",
    "out_of_scope": ROOT / "eval" / "score_dev_out_of_scope.json",
    "partial": ROOT / "eval" / "partial_dev_questions.json",
}
RESULTS_DIR = ROOT / "eval" / "results"
RUN_TIMEZONE = ZoneInfo("America/Recife")


def main(groups: list[str]) -> None:
    """Ask every development question of the given groups and save kind, score, sources, text."""
    service = build_rag_service(Settings.from_env())
    rows = []
    for group, path in DEV_FILES.items():
        if group not in groups:
            continue
        for item in json.loads(path.read_text(encoding="utf-8"))["questions"]:
            result = service.ask(item["question"])
            answer = result.answer
            rows.append({
                "id": item["id"],
                "group": group,
                "question": item["question"],
                "kind": answer.kind.value,
                "top1": round(result.retrieved[0].score, 4) if result.retrieved else None,
                "sources": [c.pages for c in answer.citations],
                "text": answer.text,
            })
            print(f"{item['id']} {group:<12} -> {answer.kind.value:<15} "
                  f"top1={rows[-1]['top1']} sources={rows[-1]['sources']}")

    now = datetime.now(RUN_TIMEZONE)
    out = RESULTS_DIR / f"dev_end_to_end_{'_'.join(groups)}_{now:%Y-%m-%d_%H%M}.json"
    out.write_text(json.dumps({"date": now.isoformat(), "rows": rows}, ensure_ascii=False,
                              indent=2), encoding="utf-8")
    print(f"saved to {out}")


if __name__ == "__main__":
    main(sys.argv[1:] or list(DEV_FILES))
