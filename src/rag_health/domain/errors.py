"""Errors that cross layers (the API handles them without knowing the concrete LLM client)."""


class LlmError(Exception):
    """The LLM service failed or returned something unusable."""
