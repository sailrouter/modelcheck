"""Per-client request limits for the paid SR.Intelligence calls.

A sliding window per (kind, client): the times of the client's recent
requests are kept, and a request is refused when the window already holds
the limit. In memory only: a restart clears it, the daily token budget in
the database (chat.check_budget) is the hard stop.
"""

from __future__ import annotations

import threading
import time
from collections import deque

_lock = threading.Lock()
_seen: dict[tuple[str, str], deque[float]] = {}


def allow(kind: str, client: str, limits: tuple[tuple[int, float], ...]) -> bool:
    """Record a request and say whether it is allowed. `limits` are
    (at most this many, per this many seconds) pairs, all of which apply."""
    now = time.monotonic()
    longest = max(window for _count, window in limits)
    with _lock:
        times = _seen.setdefault((kind, client), deque())
        while times and now - times[0] > longest:
            times.popleft()
        for count, window in limits:
            if sum(1 for t in times if now - t <= window) >= count:
                return False
        times.append(now)
    return True


def reset() -> None:
    """Forget every client (tests)."""
    with _lock:
        _seen.clear()
