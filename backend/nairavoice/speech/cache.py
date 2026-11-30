"""Keeps provider costs bounded for speech synthesis.

Speech must work before sign in (the welcome and onboarding are spoken), so
the synthesize endpoint is open. Two guards make that safe: a small cache,
so the same sentence is paid for once, and a per client rate limit for
requests that miss the cache.
"""

from __future__ import annotations

import threading
import time
from collections import OrderedDict, deque

from nairavoice.speech.base import Synthesis


class SynthesisCache:
    def __init__(self, size: int = 256) -> None:
        self._items: OrderedDict[tuple[str, str, str | None], Synthesis] = OrderedDict()
        self._size = size
        self._lock = threading.Lock()

    def get(self, key: tuple[str, str, str | None]) -> Synthesis | None:
        with self._lock:
            item = self._items.get(key)
            if item is not None:
                self._items.move_to_end(key)
            return item

    def put(self, key: tuple[str, str, str | None], value: Synthesis) -> None:
        with self._lock:
            self._items[key] = value
            self._items.move_to_end(key)
            while len(self._items) > self._size:
                self._items.popitem(last=False)


class RateLimiter:
    """At most ``limit`` calls per ``window`` seconds for each client key."""

    def __init__(self, limit: int, window: float = 60.0) -> None:
        self._limit = limit
        self._window = window
        self._calls: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            calls = self._calls.setdefault(key, deque())
            while calls and now - calls[0] > self._window:
                calls.popleft()
            if len(calls) >= self._limit:
                return False
            calls.append(now)
            return True
