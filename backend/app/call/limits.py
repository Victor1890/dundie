"""Ends a call when the learner is silent for too long (spec section 7).

The clock starts when `start()` is called (at `session_ready`), runs on learner speech
only (`speech()`), and is never reset by Eimy. It warns `warn_s` before it ends the call.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable, Coroutine
from typing import Any


class SilenceLimit:
    def __init__(
        self,
        limit_s: float,
        warn_s: float,
        on_warning: Callable[[int], Awaitable[None]],
        on_cleared: Callable[[], Coroutine[Any, Any, None]],
        on_end: Callable[[], Awaitable[None]],
    ) -> None:
        self._limit = limit_s
        self._warn = warn_s
        self._on_warning = on_warning
        self._on_cleared = on_cleared
        self._on_end = on_end
        self._last_speech = 0.0
        self._warned = False
        self._task: asyncio.Task[None] | None = None
        self._pending: set[asyncio.Task[None]] = set()

    def start(self) -> None:
        self._last_speech = time.monotonic()
        self._task = asyncio.create_task(self._run())

    def speech(self) -> None:
        """The learner is talking: restart the clock, clear a warning."""
        self._last_speech = time.monotonic()
        if self._warned:
            self._warned = False
            t = asyncio.create_task(self._on_cleared())
            self._pending.add(t)
            t.add_done_callback(self._pending.discard)

    async def _run(self) -> None:
        while True:
            left = self._last_speech + self._limit - time.monotonic()
            if left <= 0:
                await self._on_end()
                return
            if not self._warned and left <= self._warn:
                self._warned = True
                await self._on_warning(round(left))
                continue
            await asyncio.sleep(max(left if self._warned else left - self._warn, 0.01))

    async def close(self) -> None:
        for t in [self._task, *self._pending]:
            if t and t is not asyncio.current_task():
                t.cancel()
