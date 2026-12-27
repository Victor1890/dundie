"""Call time limit and learner-silence limit (spec section 7).

The silence clock starts when `start()` is called (at `session_ready`), runs on learner
speech only (`speech()`), and is never reset by Eimy. Each limit warns `warn_s` before it
ends the call.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable, Coroutine
from typing import Any


class CallLimits:
    def __init__(
        self,
        time_limit_s: float,
        silence_limit_s: float,
        warn_s: float,
        on_warning: Callable[[str, int], Awaitable[None]],
        on_cleared: Callable[[], Coroutine[Any, Any, None]],
        on_end: Callable[[str], Awaitable[None]],
    ) -> None:
        self._time_limit = time_limit_s
        self._silence_limit = silence_limit_s
        self._warn = warn_s
        self._on_warning = on_warning
        self._on_cleared = on_cleared
        self._on_end = on_end
        self._started = 0.0
        self._last_speech = 0.0
        self._warned: set[str] = set()
        self._task: asyncio.Task[None] | None = None
        self._pending: set[asyncio.Task[None]] = set()

    def start(self) -> None:
        self._started = self._last_speech = time.monotonic()
        self._task = asyncio.create_task(self._run())

    def speech(self) -> None:
        """The learner is talking: restart the silence clock, clear a silence warning."""
        self._last_speech = time.monotonic()
        if "silence" in self._warned:
            self._warned.discard("silence")
            t = asyncio.create_task(self._on_cleared())
            self._pending.add(t)
            t.add_done_callback(self._pending.discard)

    async def _run(self) -> None:
        while True:
            now = time.monotonic()
            deadlines = {
                "time_limit": self._started + self._time_limit,
                "silence": self._last_speech + self._silence_limit,
            }
            for reason, end_at in deadlines.items():
                if now >= end_at:
                    await self._on_end(reason)
                    return
            wake = min(deadlines.values())
            for reason, end_at in deadlines.items():
                warn_at = end_at - self._warn
                if reason in self._warned:
                    continue
                if now >= warn_at:
                    self._warned.add(reason)
                    await self._on_warning(reason, max(round(end_at - now), 0))
                else:
                    wake = min(wake, warn_at)
            await asyncio.sleep(max(wake - time.monotonic(), 0.01))

    async def close(self) -> None:
        for t in [self._task, *self._pending]:
            if t and t is not asyncio.current_task():
                t.cancel()
