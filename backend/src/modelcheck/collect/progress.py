"""What the collector is doing right now, for the page's progress bar.

The collector thread writes, the web server threads read; a lock keeps a
snapshot consistent. `finished_at` changes whenever a run ends, so the
page knows when to reload its data.
"""

from __future__ import annotations

import threading
import time
from typing import Any

_lock = threading.Lock()
_state: dict[str, Any] = {
    "busy": False,
    "phase": "",
    "done": 0,
    "total": 0,
    "step": "",
    "current": "",
    "started_at": 0.0,
    "finished_at": 0,
}


def start(phase: str, total: int) -> None:
    """A run begins: `phase` names it, `total` is the number of steps.
    `started_at` tells one run from the next (the page hides a run's
    overlay when asked, and shows it again for the next run)."""
    with _lock:
        _state.update(busy=True, phase=phase, done=0, total=total, step="", current="",
                      started_at=time.time())


def working_on(step: str, station: str) -> None:
    """The next step is under way: `step` is a code the page writes out in
    its language, `station` the station's name and code."""
    with _lock:
        _state.update(step=step, current=station)


def step() -> None:
    """One step is done."""
    with _lock:
        _state["done"] = min(_state["done"] + 1, _state["total"])


def finish() -> None:
    with _lock:
        _state.update(busy=False, step="", current="", done=_state["total"],
                      finished_at=int(time.time()))


def snapshot() -> dict[str, Any]:
    with _lock:
        return dict(_state)
