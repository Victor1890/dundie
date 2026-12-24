"""Talk to the model server from the terminal: microphone in, speakers out, no backend or browser.

    venv/bin/python scripts/talk.py      # Ctrl-C hangs up

Uses the server on the port if one is up. If not, starts one and stops it after the call.

macOS only: its voice processing audio unit keeps the model from hearing itself on speakers.
"""

from __future__ import annotations

import argparse
import contextlib
import ctypes
import json
import os
import queue
import socket
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Iterator
from ctypes import POINTER, byref, c_double, c_int32, c_uint32, c_void_p
from pathlib import Path

START, AUDIO, END, READY, TEXT, BUSY, ERROR = 1, 2, 3, 4, 5, 6, 7
FRAME_SAMPLES = 1920  # 80 ms at 24 kHz
FRAME_BYTES = FRAME_SAMPLES * 4
LATE_FRAMES = 5  # 400 ms behind: an interruption lands noticeably late
RUN_SERVER = Path(__file__).resolve().parent / "run-duplex.sh"
SERVER_LOG = Path(tempfile.gettempdir()) / "duplex-server.log"
PROMPT = (
    "You are Eimy, an English teacher for adult learners. Chat about the student's day. "
    "When the student makes a grammar mistake, repeat the sentence correctly, then ask a "
    "follow-up question. Keep answers short."
)


def frame(kind: int, payload: bytes = b"") -> bytes:
    return bytes([kind]) + len(payload).to_bytes(4, "big") + payload


def read_frame(stream) -> tuple[int, bytes]:
    head = stream.read(5)
    size = int.from_bytes(head[1:], "big")
    payload = stream.read(size)
    if len(head) < 5 or len(payload) < size:
        raise ConnectionError("the model server closed the connection")
    return head[0], payload


class _Component(ctypes.Structure):  # AudioComponentDescription
    _fields_ = [(n, c_uint32) for n in ("type", "subtype", "maker", "flags", "mask")]


class _Format(ctypes.Structure):  # AudioStreamBasicDescription
    _fields_ = [("rate", c_double)] + [
        (n, c_uint32)
        for n in ("id", "flags", "packet_bytes", "packet_frames", "frame_bytes")
        + ("channels", "bits", "reserved")
    ]


class _Buffers(ctypes.Structure):  # AudioBufferList with one buffer
    # AudioBuffer starts on an 8-byte boundary, hence the pad
    _fields_ = [(n, c_uint32) for n in ("count", "pad", "channels", "size")] + [("data", c_void_p)]


_Render = ctypes.CFUNCTYPE(
    c_int32, c_void_p, POINTER(c_uint32), c_void_p, c_uint32, c_uint32, POINTER(_Buffers)
)


class _Callback(ctypes.Structure):  # AURenderCallbackStruct
    _fields_ = [("proc", _Render), ("context", c_void_p)]


@contextlib.contextmanager
def voice_io(on_mic: Callable[[bytes], None], on_speaker: Callable[[int], bytes]) -> Iterator[None]:
    """Default microphone and speakers with the echo removed, as 24 kHz mono float32.

    `on_mic` gets each block of audio. `on_speaker` returns up to the given number of bytes.
    """
    lib = ctypes.CDLL("/System/Library/Frameworks/AudioToolbox.framework/AudioToolbox")
    lib.AudioComponentFindNext.restype = c_void_p
    lib.AudioComponentFindNext.argtypes = [c_void_p, c_void_p]
    lib.AudioComponentInstanceNew.argtypes = [c_void_p, c_void_p]
    lib.AudioUnitSetProperty.argtypes = [c_void_p] + [c_uint32] * 3 + [c_void_p, c_uint32]
    lib.AudioUnitRender.argtypes = [c_void_p] * 3 + [c_uint32] * 2 + [c_void_p]
    for name in ("AudioUnitInitialize", "AudioOutputUnitStart", "AudioOutputUnitStop"):
        getattr(lib, name).argtypes = [c_void_p]
    lib.AudioComponentInstanceDispose.argtypes = [c_void_p]

    def check(status: int, what: str) -> None:
        if status:
            raise OSError(f"macOS audio: {what} failed ({status})")

    code = lambda name: int.from_bytes(name, "big")  # noqa: E731
    wanted = _Component(code(b"auou"), code(b"vpio"), code(b"appl"))
    unit = c_void_p()
    component = lib.AudioComponentFindNext(None, byref(wanted))
    check(lib.AudioComponentInstanceNew(component, byref(unit)), "opening the voice unit")

    @_Render
    def mic(_context, flags, when, bus, frames, _data):
        block = ctypes.create_string_buffer(frames * 4)
        buffers = _Buffers(1, 0, 1, frames * 4, ctypes.addressof(block))
        status = lib.AudioUnitRender(unit, flags, when, bus, frames, byref(buffers))
        if status == 0:
            on_mic(block.raw)
        return status

    @_Render
    def speaker(_context, _flags, _when, _bus, _frames, data):
        out = data.contents
        ctypes.memmove(out.data, on_speaker(out.size).ljust(out.size, b"\0"), out.size)
        return 0

    pcm = _Format(24000, code(b"lpcm"), 9, 4, 1, 4, 1, 32)  # 9: packed float
    output, input_ = 0, 1  # the unit's two buses
    settings = (  # what, property, scope (0 global, 1 input, 2 output), bus, value
        ("enabling the microphone", 2003, 1, input_, c_uint32(1)),
        ("setting the microphone format", 8, 2, input_, pcm),
        ("setting the speaker format", 8, 1, output, pcm),
        ("setting the microphone callback", 2005, 0, output, _Callback(mic)),
        ("setting the speaker callback", 23, 1, output, _Callback(speaker)),
    )
    try:
        for what, prop, scope, bus, value in settings:
            size = ctypes.sizeof(value)
            check(lib.AudioUnitSetProperty(unit, prop, scope, bus, byref(value), size), what)
        check(lib.AudioUnitInitialize(unit), "starting voice processing")
        check(lib.AudioOutputUnitStart(unit), "starting audio")
        yield
    finally:
        lib.AudioOutputUnitStop(unit)
        lib.AudioComponentInstanceDispose(unit)


def start_server(port: int) -> subprocess.Popen:
    """Start the model server and wait until it listens, which it does once the model is loaded."""
    print(f"Starting the model server, up to a minute. Log: {SERVER_LOG}", flush=True)
    with open(SERVER_LOG, "w") as log:
        server = subprocess.Popen(
            [str(RUN_SERVER)],
            env={**os.environ, "DUPLEX_PORT": str(port)},
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=log,
            start_new_session=True,  # Ctrl-C hangs up first, then main() stops the server
        )
    try:
        while server.poll() is None:
            try:
                socket.create_connection(("127.0.0.1", port)).close()
                return server
            except ConnectionRefusedError:
                time.sleep(0.5)
    except BaseException:
        stop_server(server)
        raise
    raise ConnectionError(f"the model server did not start:\n{SERVER_LOG.read_text()[-500:]}")


def stop_server(server: subprocess.Popen) -> None:
    server.terminate()
    try:
        server.wait(10)
    except subprocess.TimeoutExpired:
        server.kill()


def connect(host: str, port: int) -> tuple[socket.socket, subprocess.Popen | None]:
    """A connection, plus the server process when this script had to start it."""
    try:
        return socket.create_connection((host, port)), None
    except ConnectionRefusedError:
        if host not in ("127.0.0.1", "localhost"):
            raise
    server = start_server(port)
    time.sleep(0.2)  # the server frees its one slot when the wait's connection closes
    return socket.create_connection((host, port)), server


def talk(sock: socket.socket, voice: str, prompt: str) -> None:
    stream = sock.makefile("rb")
    print("Loading the voice and prompt, about 5 s...", flush=True)
    sock.sendall(frame(START, json.dumps({"voice": voice, "prompt": prompt}).encode()))
    kind, payload = read_frame(stream)
    if kind != READY:
        raise ConnectionError(payload.decode(errors="replace") or "the model server refused")

    mic: queue.Queue[bytes | None] = queue.Queue()
    heard, speaker = bytearray(), bytearray()
    captured = 0

    def on_mic(data: bytes) -> None:
        nonlocal captured
        heard.extend(data)
        while len(heard) >= FRAME_BYTES:
            mic.put(bytes(heard[:FRAME_BYTES]))
            del heard[:FRAME_BYTES]
            captured += 1

    def on_speaker(size: int) -> bytes:
        data = bytes(speaker[:size])
        del speaker[: len(data)]
        return data

    def send() -> None:
        try:
            while (data := mic.get()) is not None:
                sock.sendall(frame(AUDIO, data))
            sock.sendall(frame(END))
        except OSError:
            pass  # the read loop reports a lost connection

    sender = threading.Thread(target=send, daemon=True)
    sender.start()
    answered, late = 0, False
    try:
        with voice_io(on_mic, on_speaker):
            print("Connected. Talk, and interrupt it. Ctrl-C hangs up.\n", flush=True)
            while True:
                kind, payload = read_frame(stream)
                if kind == AUDIO:
                    answered += 1
                    speaker.extend(payload)
                    model, playback = captured - answered, len(speaker) // FRAME_BYTES
                    if (model + playback >= LATE_FRAMES) != late:
                        late = not late
                        note = f"late: model {model * 80} ms, playback {playback * 80} ms"
                        print(f"\n[{note if late else 'caught up'}]", flush=True)
                elif kind == TEXT:
                    print(payload.decode(errors="replace"), end="", flush=True)
                elif kind in (ERROR, BUSY):
                    raise ConnectionError(payload.decode(errors="replace"))
    finally:
        mic.put(None)
        sender.join(timeout=1)


def main() -> None:
    ap = argparse.ArgumentParser(description="Talk to the model server without the backend.")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=int(os.environ.get("DUPLEX_PORT", "4100")))
    ap.add_argument("--voice", default=os.environ.get("DUPLEX_VOICE", "VARF0"))
    ap.add_argument("--prompt", default=PROMPT)
    args = ap.parse_args()
    if sys.platform != "darwin":
        sys.exit("talk.py needs macOS: it uses its echo cancellation.")
    server = None
    try:
        sock, server = connect(args.host, args.port)
        with sock:
            talk(sock, args.voice, args.prompt)
    except KeyboardInterrupt:
        print("\nCall ended.")
    except OSError as e:
        sys.exit(f"\nERROR: {e}")
    finally:
        if server:
            stop_server(server)


if __name__ == "__main__":
    main()
