"""Relay between one browser call and the PersonaPlex model server.

Wire format (server-duplex/README.md, Protocol): 1 byte type, 4 bytes big-endian length, payload.
Browser audio is float32 24 kHz; it is re-sliced into 1920-sample (80 ms) frames
on an 80 ms clock, with silence when no microphone frame is ready.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import numpy as np
from config import DuplexConfig

logger = logging.getLogger(__name__)

START, AUDIO, END, READY, TEXT, BUSY, ERROR = 1, 2, 3, 4, 5, 6, 7

FRAME_SAMPLES = 1920
FRAME_BYTES = FRAME_SAMPLES * 4
FRAME_S = 0.08
MAX_BUFFER_BYTES = 5 * FRAME_BYTES  # 400 ms


# These hold the model server's one slot; calls wait until they let go.
_probing = False
_leaving: asyncio.Task[None] | None = None  # a call that ended, until the server closes it


async def probe_model_server(cfg: DuplexConfig, timeout_s: float = 0.5) -> str:
    """Health of the model server: `down`, `busy` or `up`. Sends nothing, imports no PyTorch."""
    global _probing
    _probing = True
    try:
        return await _probe(cfg, timeout_s)
    finally:
        _probing = False


async def _probe(cfg: DuplexConfig, timeout_s: float) -> str:
    try:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(cfg.host, cfg.port), timeout_s
        )
    except (OSError, asyncio.TimeoutError):
        return "down"
    try:
        # A busy server answers a new client with BUSY at once; a free one waits for `start`.
        kind, _ = await asyncio.wait_for(_read_frame(reader), 0.2)
        return "busy" if kind == BUSY else "up"
    except (asyncio.TimeoutError, asyncio.IncompleteReadError, OSError):
        return "up"
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except OSError:
            pass


async def _leave(
    reader: asyncio.StreamReader, writer: asyncio.StreamWriter, timeout_s: float
) -> None:
    """Send `end` and wait for the server to close. It cannot stop while it loads a call."""
    try:
        writer.write(_frame(END))
        await asyncio.wait_for(reader.read(), timeout_s)
    except (asyncio.TimeoutError, OSError):
        pass
    finally:
        writer.close()


class DuplexError(Exception):
    """The model server refused or failed the call. `busy` is True when it is in use."""

    def __init__(self, message: str, busy: bool = False) -> None:
        super().__init__(message)
        self.busy = busy


async def _read_frame(reader: asyncio.StreamReader) -> tuple[int, bytes]:
    head = await reader.readexactly(5)
    return head[0], await reader.readexactly(int.from_bytes(head[1:], "big"))


def _frame(kind: int, payload: bytes = b"") -> bytes:
    return bytes([kind]) + len(payload).to_bytes(4, "big") + payload


@dataclass
class RelayCallbacks:
    on_audio: Callable[[bytes], Awaitable[None]]
    on_text: Callable[[str], Awaitable[None]]
    on_end: Callable[[str], Awaitable[None]]  # server closed or failed; arg is the reason


class DuplexRelay:
    def __init__(self, cfg: DuplexConfig, prompt: str, callbacks: RelayCallbacks) -> None:
        self._cfg = cfg
        self._prompt = prompt
        self._cb = callbacks
        self._buf = bytearray()
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._tasks: list[asyncio.Task[None]] = []
        self._closing = False

    async def start(self) -> None:
        """Connect (with retries), send `start`, wait for `ready`. Raises DuplexError."""
        await self._connect()
        assert self._reader and self._writer
        start = json.dumps({"voice": self._cfg.voice, "prompt": self._prompt})
        self._writer.write(_frame(START, start.encode()))
        await self._writer.drain()
        try:
            kind, payload = await asyncio.wait_for(
                _read_frame(self._reader), self._cfg.ready_timeout_s
            )
        except (asyncio.TimeoutError, asyncio.IncompleteReadError, OSError) as e:
            await self.close()
            raise DuplexError(f"model server did not become ready: {e!r}") from e
        if kind != READY:
            await self.close()
            msg = payload.decode(errors="replace") or "model server error"
            raise DuplexError(msg, busy=kind == BUSY)
        self._tasks = [asyncio.create_task(self._clock()), asyncio.create_task(self._read())]

    async def _connect(self) -> None:
        last: Exception | None = None
        while _probing or (_leaving and not _leaving.done()):
            await asyncio.sleep(0.01)
        for attempt in range(self._cfg.connect_retries):
            try:
                self._reader, self._writer = await asyncio.open_connection(
                    self._cfg.host, self._cfg.port
                )
                return
            except OSError as e:
                last = e
                logger.warning("model server connect failed (%d): %s", attempt + 1, e)
                await asyncio.sleep(self._cfg.connect_retry_s)
        raise DuplexError(f"cannot reach model server: {last}")

    def feed(self, data: bytes) -> bool:
        """Buffer browser audio. Returns False when older audio had to be dropped."""
        self._buf += data[: len(data) // 4 * 4]
        over = len(self._buf) - MAX_BUFFER_BYTES
        if over > 0:
            del self._buf[:over]
            return False
        return True

    async def _clock(self) -> None:
        assert self._writer
        loop = asyncio.get_running_loop()
        next_at = loop.time()
        try:
            while True:
                if len(self._buf) >= FRAME_BYTES:
                    frame = bytes(self._buf[:FRAME_BYTES])
                    del self._buf[:FRAME_BYTES]
                else:
                    frame = bytes(FRAME_BYTES)
                self._writer.write(_frame(AUDIO, frame))
                await self._writer.drain()
                next_at += FRAME_S
                delay = next_at - loop.time()
                if delay < -FRAME_S:  # fell behind: resync instead of bursting
                    next_at = loop.time()
                    delay = 0
                await asyncio.sleep(max(delay, 0))
        except (ConnectionError, OSError):
            pass

    async def _read(self) -> None:
        assert self._reader
        reason = "model server closed the connection"
        try:
            while True:
                kind, payload = await _read_frame(self._reader)
                if kind == AUDIO:
                    await self._cb.on_audio(payload)
                elif kind == TEXT:
                    await self._cb.on_text(payload.decode(errors="replace"))
                elif kind in (ERROR, BUSY):
                    reason = payload.decode(errors="replace") or "model server error"
                    break
        except (asyncio.IncompleteReadError, ConnectionError, OSError):
            pass
        if not self._closing:
            await self._cb.on_end(reason)

    async def close(self) -> None:
        """End the conversation without waiting for the server. Safe to call twice."""
        global _leaving
        self._closing = True
        for t in self._tasks:
            t.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        if self._reader and self._writer:
            _leaving = asyncio.create_task(
                _leave(self._reader, self._writer, self._cfg.ready_timeout_s)
            )
            self._writer = None


SPEAKING_LEVEL = 0.01  # RMS of a float32 output frame that counts as Eimy talking
SPEAKING_HANG_FRAMES = 3  # quiet frames (240 ms) before `speaking` turns false
UTTERANCE_QUIET_S = 1.0  # no text for this long ends an utterance


def output_level(frame: bytes) -> float:
    """RMS loudness of a float32 audio frame."""
    x = np.frombuffer(frame[: len(frame) // 4 * 4], dtype="<f4")
    return float(np.sqrt(np.mean(x * x))) if len(x) else 0.0


class UtteranceTracker:
    """Turns Eimy's output into `speaking` flips and whole utterances.

    `audio()` takes each output frame; `text()` takes each streamed piece: a word or
    part of one, where a leading space starts a new word. An utterance
    ends after `quiet_s` without text, or when `flush()` is called.
    """

    def __init__(
        self,
        on_speaking: Callable[[bool], Awaitable[None]],
        on_utterance: Callable[[str], Awaitable[None]],
        quiet_s: float = UTTERANCE_QUIET_S,
    ) -> None:
        self._on_speaking = on_speaking
        self._on_utterance = on_utterance
        self._quiet_s = quiet_s
        self._pieces: list[str] = []
        self._timer: asyncio.Task[None] | None = None
        self._speaking = False
        self._quiet_frames = 0

    async def audio(self, frame: bytes) -> None:
        if output_level(frame) >= SPEAKING_LEVEL:
            self._quiet_frames = 0
            if not self._speaking:
                self._speaking = True
                await self._on_speaking(True)
        elif self._speaking:
            self._quiet_frames += 1
            if self._quiet_frames >= SPEAKING_HANG_FRAMES:
                self._speaking = False
                await self._on_speaking(False)

    def text(self, piece: str) -> None:
        if not piece:
            return
        self._pieces.append(piece)
        if self._timer:
            self._timer.cancel()
        self._timer = asyncio.create_task(self._after_quiet())

    async def _after_quiet(self) -> None:
        await asyncio.sleep(self._quiet_s)
        self._timer = None
        await self._emit()

    async def _emit(self) -> None:
        text = "".join(self._pieces).strip()
        self._pieces = []
        if text:
            await self._on_utterance(text)

    async def flush(self) -> None:
        """End the open utterance now (call ended)."""
        if self._timer:
            self._timer.cancel()
            self._timer = None
        await self._emit()
