"""Compare embedding models on the development questions (step 2.3).

For each model it embeds every chunk of the guide, runs each question through a plain
cosine-similarity search and records: hit@1, hit@3, hit@5, MRR, how many chunks are longer than
the model's input limit (truncation) and how long the indexing took.

Run from the project root:
    python eval/compare_embeddings.py            # all models
    python eval/compare_embeddings.py 0 2        # only models 0 and 2 (indexes in MODELS)
Results of the same day are merged into one file, so models can be run one at a time.
"""

# --- Libraries ---
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo  # ZoneInfo: time zones by name

import numpy as np  # numpy: vector math for the similarity search
from sentence_transformers import SentenceTransformer  # loads and runs embedding models

# --- Project code ---
from rag_health.domain.models import Chunk
from rag_health.ingestion.chunker import SectionChunker
from rag_health.ingestion.guide_config import (
    GUIDE_CHAPTERS,
    GUIDE_DOCUMENT,
    GUIDE_FIRST_PAGE,
    GUIDE_FOOTER_HEIGHT,
    GUIDE_HEADER_HEIGHT,
    GUIDE_IGNORED_HEADINGS,
    GUIDE_LAST_PAGE,
)
from rag_health.ingestion.pdf_loader import PdfPageLoader

ROOT = Path(__file__).parents[1]
GUIDE_PDF = ROOT / "data" / "guia.pdf"
QUESTIONS_FILE = ROOT / "eval" / "embedding_dev_questions.json"
RESULTS_DIR = ROOT / "eval" / "results"
MAX_CHARS = 1000  # chunk size limit being validated (same as step 2.2)
TOP_K = 5  # deepest rank looked at
# Results are dated in the project's local time; the machine clock may be in UTC
RUN_TIMEZONE = ZoneInfo("America/Recife")

# Models compared. query_prefix/passage_prefix: E5 models were trained with these markers and
# perform worse without them; the other models take the text as is.
MODELS = [
    {"name": "sentence-transformers/all-MiniLM-L6-v2", "query_prefix": "", "passage_prefix": "",
     "note": "baseline used in contract-rag-assistant (English-only training)"},
    {"name": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
     "query_prefix": "", "passage_prefix": "", "note": "small multilingual"},
    {"name": "intfloat/multilingual-e5-small", "query_prefix": "query: ",
     "passage_prefix": "passage: ", "note": "small multilingual, 512-token input"},
    {"name": "intfloat/multilingual-e5-base", "query_prefix": "query: ",
     "passage_prefix": "passage: ", "note": "medium multilingual, 512-token input"},
]


def build_chunks() -> list[Chunk]:
    """Run the same ingestion as step 2.2 and return the chunks of the guide."""
    loader = PdfPageLoader(
        first_page=GUIDE_FIRST_PAGE,
        last_page=GUIDE_LAST_PAGE,
        header_height=GUIDE_HEADER_HEIGHT,
        footer_height=GUIDE_FOOTER_HEIGHT,
    )
    chunker = SectionChunker(
        GUIDE_CHAPTERS, ignored_headings=GUIDE_IGNORED_HEADINGS, max_chars=MAX_CHARS
    )
    return chunker.chunk(loader.load(GUIDE_PDF), GUIDE_DOCUMENT)


def is_hit(chunk: Chunk, question: dict) -> bool:
    """True when the chunk is from the expected chapter and contains the expected text."""
    return chunk.chapter.startswith(question["chapter"]) and bool(
        re.search(question["text"], chunk.text)
    )


def evaluate_model(spec: dict, chunks: list[Chunk], questions: list[dict]) -> dict:
    """Index the chunks with one model and score it on every question."""
    model = SentenceTransformer(spec["name"], device="cpu")
    limit = model.max_seq_length  # tokens the model reads; anything after is silently dropped

    passages = [spec["passage_prefix"] + c.contextual_text for c in chunks]
    # Count tokens per chunk (+2 for the special start/end tokens the model adds)
    token_counts = [len(model.tokenizer.tokenize(p)) + 2 for p in passages]

    start = time.perf_counter()
    # normalize_embeddings=True makes the dot product equal to cosine similarity
    passage_vectors = model.encode(passages, normalize_embeddings=True, batch_size=16)
    index_seconds = time.perf_counter() - start

    query_vectors = model.encode(
        [spec["query_prefix"] + q["question"] for q in questions], normalize_embeddings=True
    )
    scores = query_vectors @ passage_vectors.T  # one row per question, one column per chunk

    per_question = []
    for question, row in zip(questions, scores):
        ranking = np.argsort(-row)[:TOP_K]  # chunk indexes from most to least similar
        # 1-based rank of the first correct chunk inside the top K, or None if not found
        rank = next((pos + 1 for pos, i in enumerate(ranking) if is_hit(chunks[i], question)), None)
        top = chunks[ranking[0]]
        per_question.append(
            {"id": question["id"], "rank": rank, "top1": f"{top.chapter[:11]} p.{top.pages}"}
        )

    ranks = [q["rank"] for q in per_question]
    total = len(questions)
    return {
        "model": spec["name"],
        "note": spec["note"],
        "max_seq_length": limit,
        "chunks_truncated": sum(n > limit for n in token_counts),
        "tokens_median": int(np.median(token_counts)),
        "tokens_max": max(token_counts),
        "hit@1": sum(r == 1 for r in ranks if r) / total,
        "hit@3": sum(r <= 3 for r in ranks if r) / total,
        "hit@5": sum(r <= 5 for r in ranks if r) / total,
        "mrr@5": sum(1 / r for r in ranks if r) / total,  # mean reciprocal rank
        "index_seconds": round(index_seconds, 1),
        "per_question": per_question,
    }


def main(model_indexes: list[int]) -> None:
    """Run the selected models, merge them into today's results file and print a summary."""
    chunks = build_chunks()
    questions = json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))["questions"]
    today = datetime.now(RUN_TIMEZONE).date().isoformat()
    out = RESULTS_DIR / f"embeddings_comparison_{today}.json"

    # Keep results already saved today for models that are not being re-run
    previous = json.loads(out.read_text(encoding="utf-8"))["results"] if out.exists() else []
    selected = [MODELS[i] for i in model_indexes]
    rerun = {spec["name"] for spec in selected}
    results = [r for r in previous if r["model"] not in rerun]
    results += [evaluate_model(spec, chunks, questions) for spec in selected]
    order = [spec["name"] for spec in MODELS]
    results.sort(key=lambda r: order.index(r["model"]))  # same order as MODELS

    run = {
        "date": today,
        "chunks": len(chunks),
        "max_chars": MAX_CHARS,
        "questions": len(questions),
        "results": results,
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf-8")

    for r in results:
        print(
            f"{r['model']:<62} limit={r['max_seq_length']:<4} truncated={r['chunks_truncated']:<3}"
            f" hit@1={r['hit@1']:.2f} hit@3={r['hit@3']:.2f} hit@5={r['hit@5']:.2f}"
            f" mrr={r['mrr@5']:.2f} index={r['index_seconds']}s"
        )
    print(f"saved to {out}")


if __name__ == "__main__":
    # Model indexes from the command line; none means every model
    main([int(arg) for arg in sys.argv[1:]] or list(range(len(MODELS))))
