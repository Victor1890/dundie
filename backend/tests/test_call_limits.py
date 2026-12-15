"""Call time and silence limits (issue #34), with short real timers."""

from __future__ import annotations

import asyncio

from core.call_limits import CallLimits


def make(time_limit, silence_limit, warn):
    ev: list[tuple] = []

    async def w(reason, left):
        ev.append(("warn", reason, left))

    async def c():
        ev.append(("clear",))

    async def e(reason):
        ev.append(("end", reason))

    return CallLimits(time_limit, silence_limit, warn, w, c, e), ev


def test_time_limit_warns_then_ends():
    asyncio.new_event_loop().run_until_complete(_test_time_limit_warns_then_ends())


async def _test_time_limit_warns_then_ends():
    lim, ev = make(0.4, 100, 0.2)
    lim.start()
    await asyncio.sleep(0.6)
    assert [x[:2] for x in ev] == [("warn", "time_limit"), ("end", "time_limit")]
    await lim.close()


def test_silence_ends_and_ignores_nothing_but_learner_speech():
    asyncio.new_event_loop().run_until_complete(_test_silence_ends_and_ignores_nothing_but_learner_speech())


async def _test_silence_ends_and_ignores_nothing_but_learner_speech():
    lim, ev = make(100, 0.4, 0.2)
    lim.start()
    await asyncio.sleep(0.6)
    assert [x[:2] for x in ev] == [("warn", "silence"), ("end", "silence")]
    await lim.close()


def test_speech_clears_silence_warning_and_restarts_clock():
    asyncio.new_event_loop().run_until_complete(_test_speech_clears_silence_warning_and_restarts_clock())


async def _test_speech_clears_silence_warning_and_restarts_clock():
    lim, ev = make(100, 0.4, 0.2)
    lim.start()
    await asyncio.sleep(0.25)
    assert ev and ev[0][:2] == ("warn", "silence")
    lim.speech()
    await asyncio.sleep(0.1)
    assert ("clear",) in ev
    await asyncio.sleep(0.2)  # 0.3 s since speech: still before the end
    assert not any(x[0] == "end" for x in ev)
    await asyncio.sleep(0.3)
    assert ev[-1] == ("end", "silence")
    await lim.close()
