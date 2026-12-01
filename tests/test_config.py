"""Tests for Settings (configuration from environment variables and .env)."""

# --- Libraries ---
from pathlib import Path

import pytest

# --- Project code ---
from rag_health.config import Settings


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """Remove the project's variables from the environment for the test."""
    for name in ("GROQ_API_KEY", "RELEVANCE_THRESHOLD", "RETRIEVE_K", "RAG_INDEX_DIR",
                 "RATE_LIMIT_PER_MINUTE"):
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


def test_reads_env_file_and_converts_types(clean_env, tmp_path: Path) -> None:
    """Values from .env are loaded and converted to the right types."""
    env = tmp_path / ".env"
    env.write_text("GROQ_API_KEY=test-key\nRELEVANCE_THRESHOLD=0.9\nRETRIEVE_K=5\n",
                   encoding="utf-8")

    settings = Settings.from_env(env)

    assert settings.groq_api_key == "test-key"
    assert settings.relevance_threshold == 0.9 and settings.retrieve_k == 5


def test_real_environment_wins_over_env_file(clean_env, tmp_path: Path) -> None:
    """A variable already set in the environment is not overridden by .env."""
    clean_env.setenv("RETRIEVE_K", "3")
    env = tmp_path / ".env"
    env.write_text("RETRIEVE_K=9\n", encoding="utf-8")

    assert Settings.from_env(env).retrieve_k == 3


def test_defaults_without_env_file(clean_env) -> None:
    """Without variables, the decided defaults are used and the key is empty."""
    settings = Settings.from_env(env_file=None)

    assert settings.groq_api_key == ""
    assert settings.relevance_threshold == 0.865 and settings.related_floor == 0.80


def test_api_key_is_hidden_when_printed() -> None:
    """Printing the settings never shows the key."""
    assert "secret-key" not in repr(Settings(groq_api_key="secret-key"))
