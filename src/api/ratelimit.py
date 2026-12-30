"""A sliding-window rate limit, kept in memory.

Each server process counts separately and a restart clears the counts. That is
enough for one small server. Several servers would need a shared store.
"""
import time
from collections import deque
from threading import Lock

from fastapi import HTTPException


class RateLimiter:
    def __init__(self, limit: int, window_seconds: float = 60.0, clock=time.monotonic):
        self.limit, self.window, self.clock = limit, window_seconds, clock
        self._hits: dict[str, deque] = {}
        self._lock = Lock()

    def check(self, key: str) -> None:
        now = self.clock()
        with self._lock:
            for k in [k for k, h in self._hits.items() if h[-1] <= now - self.window]:
                del self._hits[k]  # forget callers who have gone quiet
            hits = self._hits.setdefault(key, deque())
            while hits and hits[0] <= now - self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                raise HTTPException(429, "Too many requests. Try again in a minute.")
            hits.append(now)
