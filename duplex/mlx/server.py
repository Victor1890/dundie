"""PersonaPlex model server for Apple Silicon: the relay's TCP protocol over personaplex-mlx.

Wire format (docs/specs/personaplex-integration.md section 4): 1 byte type, 4 bytes
big-endian length, payload. Audio is float32 little-endian PCM, 24 kHz, 1920 samples.
One call at a time; a second client gets BUSY. Runs in the MLX venv that setup-duplex.sh
builds, never in the backend venv. The engine sits behind `Engine` so tests need no MLX.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import sys
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Any, Protocol

START, AUDIO, END, READY, TEXT, BUSY, ERROR = 1, 2, 3, 4, 5, 6, 7

FRAME_SAMPLES = 1920
FRAME_BYTES = FRAME_SAMPLES * 4
MAX_PAYLOAD = 64 * 1024
MEMORY_FRAMES = 750  # 60 s of call; a longer memory slows each frame toward the 80 ms limit
# rustymimi 0.4.1 fails at 4096 frames (5.5 min) and its reset() does not clear the count.
CODEC_FRAMES = 3900
NO_WORD = {0, 1, 2, 3}  # unk, bos, eos and the pad token: the model is silent, not speaking

logger = logging.getLogger("duplex-mlx")


class Engine(Protocol):
    def start(self, voice: str, prompt: str) -> None:
        """Load the voice and replay the prompt. Takes seconds."""

    def step(self, frame: bytes) -> tuple[bytes, int]:
        """One 80 ms frame in, one 80 ms frame out plus the text token for that frame."""

    def piece(self, token: int) -> str:
        """Text for a token."""

    def reset(self) -> None:
        """Forget the call."""


def _frame(kind: int, payload: bytes = b"") -> bytes:
    return bytes([kind]) + len(payload).to_bytes(4, "big") + payload


async def _read_frame(reader: asyncio.StreamReader) -> tuple[int, bytes]:
    head = await reader.readexactly(5)
    size = int.from_bytes(head[1:], "big")
    if size > MAX_PAYLOAD:
        raise ValueError(f"frame of {size} bytes")
    return head[0], await reader.readexactly(size)


class ModelServer:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        self._busy = False

    async def handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        if self._busy:
            writer.write(_frame(BUSY, b"model server is in use"))
            await self._close(writer)
            return
        self._busy = True  # a probe holds the slot until it disconnects
        started = False
        try:
            kind, payload = await _read_frame(reader)
            if kind != START:
                raise ValueError("expected START")
            args = json.loads(payload)
            await asyncio.to_thread(self._engine.start, str(args["voice"]), str(args["prompt"]))
            started = True
            writer.write(_frame(READY))
            await writer.drain()
            while True:
                kind, payload = await _read_frame(reader)
                if kind == END:
                    break
                if kind != AUDIO or len(payload) != FRAME_BYTES:
                    continue
                pcm, token = await asyncio.to_thread(self._engine.step, payload)
                writer.write(_frame(AUDIO, pcm))
                if token not in NO_WORD:
                    writer.write(_frame(TEXT, self._engine.piece(token).encode()))
                await writer.drain()
        except (asyncio.IncompleteReadError, ConnectionError, OSError):
            pass
        except Exception as e:
            logger.exception("call failed")
            try:
                writer.write(_frame(ERROR, str(e).encode()))
                await writer.drain()
            except (ConnectionError, OSError):
                pass
        finally:
            if started:
                await asyncio.to_thread(self._engine.reset)
            self._busy = False
            await self._close(writer)

    @staticmethod
    async def _close(writer: asyncio.StreamWriter) -> None:
        writer.close()
        try:
            await writer.wait_closed()
        except (ConnectionError, OSError):
            pass


async def serve(engine: Engine, host: str, port: int) -> asyncio.Server:
    return await asyncio.start_server(ModelServer(engine).handle, host, port)


class MlxEngine:
    """personaplex-mlx behind `Engine`. Reuses the port's model loading, voice replay and
    per-frame loop from live_server_mlx; adds the text token and the `start` prompt."""

    def __init__(self) -> None:
        src = os.environ.get("PERSONAPLEX_SRC")  # the pinned clone, when it is not installed
        if src:
            sys.path.insert(0, src)
        import live_server_mlx as port
        import mlx.core as mx
        import numpy as np
        import sentencepiece
        from moshi_mlx.utils import sampling

        self._port, self._mx, self._np = port, mx, np
        self._sampling = sampling
        port.load_model()
        self._spm = sentencepiece.SentencePieceProcessor(
            str(port.WEIGHTS_DIR / "tokenizer_spm_32k_3.model")
        )
        self._codec_pool = ThreadPoolExecutor(1)
        self._begin_call()

    def _new_codec(self) -> Any:
        weights = self._port.WEIGHTS_DIR / "tokenizer-e351c8d8-checkpoint125.safetensors"
        return self._port.rustymimi.Tokenizer(str(weights), num_codebooks=8)

    def _codec(self) -> Any:
        """The codec for this frame. Swaps in a fresh one before the old one runs out."""
        self._codec_frames += 1
        if self._codec_frames == CODEC_FRAMES:  # takes 0.6 s, so build it off the audio path
            self._next_codec = self._codec_pool.submit(self._new_codec)
        if self._next_codec and self._next_codec.done():
            self._port.MIMI = self._next_codec.result()
            self._codec_frames, self._next_codec = 0, None
        return self._port.MIMI

    def _begin_call(self) -> None:
        port, mx = self._port, self._mx
        port.restore_cache_state()
        self._text_sampler = self._sampling.Sampler(temp=0.7, top_k=25)
        self._audio_sampler = self._sampling.Sampler(temp=0.8, top_k=250)
        self._text_token = mx.array([[port.ZERO_TEXT_CODE]])  # the prompt ends on this token
        self._prev = mx.array(port.SILENCE_TOKENS.reshape(1, 8, 1), dtype=mx.int32)
        # The user's last two frames. The prompt was replayed with this filler tone.
        self._user = self._user_before = mx.array(port.SINE_TOKENS.reshape(1, 8, 1))

    def start(self, voice: str, prompt: str) -> None:
        self._port.load_voice_prompt(voice, prompt)  # replays, then saves the cache state
        # A full cache overwrites its oldest frames first. Those are the voice and the prompt,
        # and without them the model speaks gibberish (#18), so keep them out of the rotation.
        for layer in self._port.MODEL.transformer_cache:
            cache = layer.self_attn
            cache.keep = cache.offset
            cache.max_size = cache.offset + MEMORY_FRAMES
        self._port.MIMI = self._new_codec()
        self._codec_frames = 0
        self._next_codec: Future[Any] | None = None
        self._begin_call()

    def step(self, frame: bytes) -> tuple[bytes, int]:
        port, mx, np = self._port, self._mx, self._np
        codec = self._codec()
        audio = np.frombuffer(frame, dtype=np.float32)
        user = mx.array(codec.encode_step(audio[None, None, :]).astype(np.int64))
        # The model was trained with codebooks 1-7 one frame behind codebook 0, in both voices.
        # Same timing as LMGen.step in NVIDIA/personaplex: it hears the user one frame late.
        heard = mx.concatenate([self._user[:, :1, :], self._user_before[:, 1:, :]], axis=1)
        self._user_before, self._user = self._user, user
        inputs = [self._prev[:, cb, :] for cb in range(8)] + [heard[:, cb, :] for cb in range(8)]
        text, out = port.MODEL.sample(
            self._text_token, inputs, self._text_sampler, self._audio_sampler
        )
        mx.eval(text)
        mx.eval(out)
        aligned = mx.concatenate([self._prev[:, :1, :], out[:, 1:8, :]], axis=1)
        self._prev = out[:, :8, :]
        self._text_token = text
        tokens = np.array(aligned).astype(np.uint32)
        pcm = codec.decode_step(tokens)[0, 0].astype(np.float32)
        return pcm.tobytes(), int(np.array(text).reshape(-1)[0])

    def piece(self, token: int) -> str:
        return self._spm.id_to_piece(token).replace("\u2581", " ")

    def reset(self) -> None:
        self._begin_call()


async def _main(host: str, port: int) -> None:
    engine = await asyncio.to_thread(MlxEngine)
    server = await serve(engine, host, port)
    logger.info("model server ready on %s:%d", host, port)
    async with server:
        await server.serve_forever()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=int(os.environ.get("DUPLEX_PORT", "4100")))
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO)
    asyncio.run(_main(args.host, args.port))


if __name__ == "__main__":
    main()
