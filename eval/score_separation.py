"""Measure whether retrieval scores separate answerable from out-of-scope questions (step 3.1).

Answerable questions: eval/embedding_dev_questions.json (answer is in the guide).
Out-of-scope questions: eval/score_dev_out_of_scope.json (answer is not in the guide).
For each question it records the top-1 score and the gap between the 1st and 2nd scores, then
checks every possible cut-off on the top-1 score.

Run from the project root (needs the index from scripts/build_index.py):
    python eval/score_separation.py
"""

# --- Libraries ---
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo  # ZoneInfo: time zones by name

# --- Project code ---
from rag_health.config import Settings
from rag_health.retrieval.chroma_store import ChromaVectorStore
from rag_health.retrieval.embedder import E5Embedder
from rag_health.retrieval.retriever import VectorRetriever

ROOT = Path(__file__).parents[1]
ANSWERABLE_FILE = ROOT / "eval" / "embedding_dev_questions.json"
OUT_OF_SCOPE_FILE = ROOT / "eval" / "score_dev_out_of_scope.json"
RESULTS_DIR = ROOT / "eval" / "results"
RUN_TIMEZONE = ZoneInfo("America/Recife")  # results are dated in the project's local time


def load_questions(path: Path) -> list[dict]:
    """Read the "questions" list of a dev-set file."""
    return json.loads(path.read_text(encoding="utf-8"))["questions"]


def score_questions(retriever: VectorRetriever, questions: list[dict], label: str) -> list[dict]:
    """Top-1 score and top1-top2 gap for each question."""
    rows = []
    for question in questions:
        hits = retriever.retrieve(question["question"])
        top1 = hits[0].score
        top2 = hits[1].score if len(hits) > 1 else 0.0
        rows.append({
            "id": question["id"],
            "label": label,
            "question": question["question"],
            "top1": round(top1, 4),
            "gap": round(top1 - top2, 4),
            "top1_source": f"{hits[0].chunk.chapter[:11]} p.{hits[0].chunk.pages}",
        })
    return rows


def best_cutoff(rows: list[dict]) -> dict:
    """Try every top-1 score as a cut-off ("answer if top1 >= cut") and keep the most accurate.

    Accuracy counts answerable questions kept plus out-of-scope questions refused.
    """
    best = {"cutoff": None, "correct": -1}
    for cutoff in sorted({row["top1"] for row in rows}):
        kept = sum(r["label"] == "answerable" and r["top1"] >= cutoff for r in rows)
        refused = sum(r["label"] == "out_of_scope" and r["top1"] < cutoff for r in rows)
        if kept + refused > best["correct"]:
            best = {"cutoff": cutoff, "correct": kept + refused,
                    "answerable_kept": kept, "out_of_scope_refused": refused}
    best["total"] = len(rows)
    return best


def main() -> None:
    """Score both sets, print a table and save the results with today's date."""
    settings = Settings.from_env()  # same index and model as the API
    store = ChromaVectorStore(E5Embedder(settings.embedding_model), path=settings.index_dir)
    if store.count() == 0:
        raise SystemExit(f"Empty index at {settings.index_dir}: run scripts/build_index.py first")
    retriever = VectorRetriever(store, top_k=2)

    rows = score_questions(retriever, load_questions(ANSWERABLE_FILE), "answerable")
    rows += score_questions(retriever, load_questions(OUT_OF_SCOPE_FILE), "out_of_scope")

    def summary(label: str) -> dict:
        """Min, max and mean of the top-1 score for one group."""
        values = [r["top1"] for r in rows if r["label"] == label]
        return {"min": min(values), "max": max(values),
                "mean": round(sum(values) / len(values), 4)}

    run = {
        "date": datetime.now(RUN_TIMEZONE).date().isoformat(),
        "answerable_top1": summary("answerable"),
        "out_of_scope_top1": summary("out_of_scope"),
        "best_top1_cutoff": best_cutoff(rows),
        "rows": rows,
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out = RESULTS_DIR / f"score_separation_{run['date']}.json"
    out.write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf-8")

    for row in sorted(rows, key=lambda r: -r["top1"]):
        print(f"{row['top1']:.3f}  gap={row['gap']:.3f}  {row['label']:<13} {row['question'][:60]}")
    print("answerable:", run["answerable_top1"])
    print("out of scope:", run["out_of_scope_top1"])
    print("best cut-off:", run["best_top1_cutoff"])
    print(f"saved to {out}")


if __name__ == "__main__":
    main()
