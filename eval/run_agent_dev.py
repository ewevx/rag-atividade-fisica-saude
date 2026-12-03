"""Run the agent on its development questions and save the answers (step 6.2).

Run from the project root (needs the index and GROQ_API_KEY):
    python eval/run_agent_dev.py            # all questions
    python eval/run_agent_dev.py a01 a02    # only some ids
"""

# --- Libraries ---
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo  # ZoneInfo: time zones by name

# --- Project code ---
from rag_health.composition import build_agent_service
from rag_health.config import Settings

ROOT = Path(__file__).parents[1]
QUESTIONS = ROOT / "eval" / "agent_dev_questions.json"
RESULTS = ROOT / "eval" / "results"
RUN_TIMEZONE = ZoneInfo("America/Recife")


def main(ids: list[str]) -> None:
    """Ask the selected questions and append each answer to today's results file."""
    agent = build_agent_service(Settings.from_env())
    out = RESULTS / f"agent_dev_{datetime.now(RUN_TIMEZONE):%Y-%m-%d}.jsonl"
    for item in json.loads(QUESTIONS.read_text(encoding="utf-8"))["questions"]:
        if ids and item["id"] not in ids:
            continue
        answer = agent.ask(item["question"]).answer
        row = {"id": item["id"], "expected_tool": item["tool"], "kind": answer.kind.value,
               "sources": [c.pages for c in answer.citations], "answer": answer.text}
        with out.open("a", encoding="utf-8") as handle:  # saved at once
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"\n== {item['id']} ({item['tool']}) -> {answer.kind.value}\n{answer.text}")


if __name__ == "__main__":
    main(sys.argv[1:])
