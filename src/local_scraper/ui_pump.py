"""Thread-safe UI event pump. Tk after() must not be called from worker threads."""

from __future__ import annotations

import queue
from collections.abc import Callable
from typing import Any


class UiPump:
    def __init__(self, root: Any, handler: Callable[[Any], None], interval_ms: int = 50) -> None:
        self._root = root
        self._handler = handler
        self._queue: queue.Queue[Any] = queue.Queue()
        self._interval_ms = interval_ms
        self._alive = True
        self._root.after(self._interval_ms, self._drain)

    def post(self, event: Any) -> None:
        self._queue.put(event)

    def close(self) -> None:
        self._alive = False

    def _drain(self) -> None:
        while True:
            try:
                event = self._queue.get_nowait()
            except queue.Empty:
                break
            self._handler(event)
        if self._alive:
            self._root.after(self._interval_ms, self._drain)
