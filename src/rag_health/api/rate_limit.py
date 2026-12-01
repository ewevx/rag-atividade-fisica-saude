"""Simple per-client rate limit for the API (protects the LLM quota of a public demo).

In-memory sliding window: fine for a single server process (the demo). A deployment with
several processes would need a shared store (e.g. Redis) instead.
"""

# --- Libraries ---
import time  # time: monotonic clock
from collections import defaultdict, deque
from collections.abc import Callable


class RateLimiter:
    """Allows at most `limit` calls per `window_seconds` for each client key."""

    def __init__(
        self, limit: int, window_seconds: float = 60.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """limit < 1 disables the limit. clock exists so tests can fake time."""
        self._limit = limit
        self._window = window_seconds
        self._clock = clock
        self._calls: dict[str, deque[float]] = defaultdict(deque)  # client -> call times

    def allow(self, client: str) -> bool:
        """Register a call from `client` and say whether it is within the limit."""
        if self._limit < 1:
            return True
        now = self._clock()
        calls = self._calls[client]
        while calls and now - calls[0] >= self._window:
            calls.popleft()  # forget calls older than the window
        if len(calls) >= self._limit:
            return False
        calls.append(now)
        return True
