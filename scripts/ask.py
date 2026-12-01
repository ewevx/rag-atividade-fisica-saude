"""Ask the assistant one question from the command line (end-to-end check).

Run from the project root (needs the index and GROQ_API_KEY in .env):
    python scripts/ask.py "Quanto tempo de atividade física um idoso deve fazer?"
    python scripts/ask.py --debug "..."   # also show the passages used
"""

# --- Libraries ---
import sys

# --- Project code ---
from rag_health.composition import build_rag_service
from rag_health.config import Settings


def main(args: list[str]) -> None:
    """Build the service, ask the question and print the answer and its sources."""
    debug = "--debug" in args
    question = " ".join(a for a in args if a != "--debug").strip()
    if not question:
        sys.exit('Usage: python scripts/ask.py [--debug] "your question"')

    result = build_rag_service(Settings.from_env()).ask(question)
    answer = result.answer
    print(answer.text)
    print(f"\n[kind={answer.kind.value} refused={answer.refused} "
          f"sources={[c.pages for c in answer.citations]}]")
    if debug:
        for hit in result.context:
            print(f"  context: {hit.score:.3f} {hit.chunk.chapter} p.{hit.chunk.pages}")


if __name__ == "__main__":
    main(sys.argv[1:])
