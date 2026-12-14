"""Per-minute rate limits: a sliding window of recent requests per key, kept in this process's memory.

Daily allowances (entitlements.py) cap what a user spends in a day; these stop bursts within it: a script
hammering the API, or a stuck client retrying in a loop. In memory, so each server process counts on its
own: right for the single instance Studora runs on (see docs/TECH_SPEC.md §19). More instances would need a
shared store such as Redis.
"""
import math
import threading
import time
from collections import deque
from collections.abc import Callable


class RateLimiter:
    """At most `limit` hits per key in any `window_seconds`. Thread-safe: sync endpoints run in a thread pool."""

    def __init__(self, limit: int, window_seconds: float = 60.0, clock: Callable[[], float] = time.monotonic):
        if limit < 1 or window_seconds <= 0:
            raise ValueError("limit must be at least 1 and the window positive")
        self.limit = limit
        self.window = window_seconds
        self.clock = clock
        self.hits: dict[str, deque[float]] = {}
        self.lock = threading.Lock()

    def hit(self, key: str) -> int | None:
        """Count a request. None if it's allowed; otherwise how many whole seconds until one would be."""
        now = self.clock()
        with self.lock:
            recent = self.hits.setdefault(key, deque())
            while recent and recent[0] <= now - self.window:
                recent.popleft()
            if len(recent) >= self.limit:
                return max(1, math.ceil(recent[0] + self.window - now))   # a refused request isn't counted
            recent.append(now)
            self._forget_idle(now)
            return None

    def _forget_idle(self, now: float) -> None:
        """Drop keys with no recent hits, so memory follows active users, not everyone ever seen."""
        if len(self.hits) < 1000:
            return
        for key in [key for key, recent in self.hits.items() if not recent or recent[-1] <= now - self.window]:
            del self.hits[key]
