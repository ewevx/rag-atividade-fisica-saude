"""Tests for the API rate limiter (fake clock)."""

# --- Project code ---
from rag_health.api.rate_limit import RateLimiter


class FakeClock:
    """A clock that only moves when the test says so."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_blocks_after_limit_and_frees_after_window() -> None:
    """Two calls pass, the third is blocked, and after 60 s calls pass again."""
    clock = FakeClock()
    limiter = RateLimiter(limit=2, window_seconds=60, clock=clock)

    assert limiter.allow("ip-1") and limiter.allow("ip-1")
    assert not limiter.allow("ip-1")
    clock.now = 61
    assert limiter.allow("ip-1")


def test_clients_are_counted_separately() -> None:
    """One client's calls do not block another client."""
    limiter = RateLimiter(limit=1, clock=FakeClock())

    assert limiter.allow("ip-1") and limiter.allow("ip-2")
    assert not limiter.allow("ip-1")


def test_zero_disables_the_limit() -> None:
    """limit=0 never blocks."""
    limiter = RateLimiter(limit=0)

    assert all(limiter.allow("ip-1") for _ in range(100))
