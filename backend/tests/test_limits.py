"""The silence limit (issue #34), with short real timers."""

from __future__ import annotations

import asyncio

from call.limits import SilenceLimit


def make(limit, warn):
    ev: list[tuple] = []

    async def w(left):
        ev.append(("warn", left))

    async def c():
        ev.append(("clear",))

    async def e():
        ev.append(("end",))

    return SilenceLimit(limit, warn, w, c, e), ev


def test_silence_ends_and_ignores_nothing_but_learner_speech():
    async def go():
        lim, ev = make(0.4, 0.2)
        lim.start()
        await asyncio.sleep(0.6)
        assert [x[0] for x in ev] == ["warn", "end"]
        await lim.close()

    asyncio.run(go())


def test_speech_clears_silence_warning_and_restarts_clock():
    async def go():
        lim, ev = make(0.4, 0.2)
        lim.start()
        await asyncio.sleep(0.25)
        assert ev and ev[0][0] == "warn"
        lim.speech()
        await asyncio.sleep(0.1)
        assert ("clear",) in ev
        await asyncio.sleep(0.2)  # 0.3 s since speech: still before the end
        assert not any(x[0] == "end" for x in ev)
        await asyncio.sleep(0.3)
        assert ev[-1] == ("end",)
        await lim.close()

    asyncio.run(go())
