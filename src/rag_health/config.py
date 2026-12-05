"""Settings read from environment variables (and from the .env file, if present).

Every tunable value lives here, so no number is hard-coded inside the services.
"""

# --- Libraries ---
import os  # os: environment variables
from dataclasses import dataclass, field  # dataclass: a class that only holds values
from pathlib import Path

from dotenv import load_dotenv  # python-dotenv: loads .env into the environment

ROOT = Path(__file__).parents[2]  # project root (src/rag_health/config.py -> root)


@dataclass(frozen=True)
class Settings:
    """All settings of the application; defaults are the values decided in CLAUDE.md."""

    groq_api_key: str = field(repr=False)  # never shown when the settings are printed
    llm_model: str = "openai/gpt-oss-20b"  # decision 11
    embedding_model: str = "intfloat/multilingual-e5-small"  # decision 3
    index_dir: Path = ROOT / "chroma_db"
    relevance_threshold: float = 0.865  # decision 10: full answer allowed from here
    related_floor: float = 0.80  # partial answer allowed from here (decision 12)
    retrieve_k: int = 8  # passages searched before the audience filter
    context_k: int = 4  # passages given to the LLM
    condition_slots: int = 2  # of those, most taken by passages about a named condition (7.3)
    rate_limit_per_minute: int = 10  # /ask requests per client IP per minute (protects the quota)
    use_agent: bool = False  # True: the API answers with the agent (step 6.2) instead of the RAG
    agent_max_steps: int = 4  # rounds of tool calls before the agent must answer
    llm_max_tokens: int = 500  # longest answer the generator may write
    llm_timeout_seconds: float = 60.0  # one Groq request
    llm_max_retries: int = 4  # repeats after a rate limit (429) or a temporary server error
    llm_max_wait_seconds: float = 30.0  # longest wait between two repeats
    chunk_max_chars: int = 1000  # chunk size validated in steps 2.2 and 2.3

    @classmethod
    def from_env(cls, env_file: Path | None = ROOT / ".env") -> "Settings":
        """Build the settings from the environment; .env values never override real ones."""
        if env_file is not None and env_file.exists():
            load_dotenv(env_file, override=False)
        defaults = cls(groq_api_key="")
        return cls(
            groq_api_key=os.environ.get("GROQ_API_KEY", ""),
            llm_model=os.environ.get("LLM_MODEL", defaults.llm_model),
            embedding_model=os.environ.get("EMBEDDING_MODEL", defaults.embedding_model),
            index_dir=Path(os.environ.get("RAG_INDEX_DIR", defaults.index_dir)),
            relevance_threshold=float(
                os.environ.get("RELEVANCE_THRESHOLD", defaults.relevance_threshold)
            ),
            related_floor=float(os.environ.get("RELATED_FLOOR", defaults.related_floor)),
            retrieve_k=int(os.environ.get("RETRIEVE_K", defaults.retrieve_k)),
            context_k=int(os.environ.get("CONTEXT_K", defaults.context_k)),
            condition_slots=int(os.environ.get("CONDITION_SLOTS", defaults.condition_slots)),
            use_agent=os.environ.get("USE_AGENT", "false").strip().lower() in ("1", "true", "yes"),
            agent_max_steps=int(os.environ.get("AGENT_MAX_STEPS", defaults.agent_max_steps)),
            rate_limit_per_minute=int(
                os.environ.get("RATE_LIMIT_PER_MINUTE", defaults.rate_limit_per_minute)
            ),
        )
