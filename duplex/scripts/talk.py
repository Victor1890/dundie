"""Talk to the model server from the terminal: microphone in, speakers out, no backend or browser.

    venv/bin/python scripts/talk.py      # Ctrl-C hangs up

Uses the server on the port if one is up. If not, starts one and stops it after the call.

Wear headphones. There is no echo cancellation here, so on speakers the model hears itself.
"""

from __future__ import annotations

import argparse
import json
import os
import queue
import socket
import subprocess
import sys
import tempfile
import threading
import time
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


def talk(sock: socket.socket, voice: str, prompt: str, sd) -> None:
    stream = sock.makefile("rb")
    print("Loading the voice and prompt, about 5 s...", flush=True)
    sock.sendall(frame(START, json.dumps({"voice": voice, "prompt": prompt}).encode()))
    kind, payload = read_frame(stream)
    if kind != READY:
        raise ConnectionError(payload.decode(errors="replace") or "the model server refused")

    mic: queue.Queue[bytes | None] = queue.Queue()
    speaker: queue.Queue[bytes] = queue.Queue()
    captured = 0

    def on_mic(data, _frames, _time, _status) -> None:
        nonlocal captured
        captured += 1
        mic.put(bytes(data))

    def on_speaker(out, _frames, _time, _status) -> None:
        try:
            out[:] = speaker.get_nowait()
        except queue.Empty:
            out[:] = bytes(FRAME_BYTES)

    def send() -> None:
        try:
            while (data := mic.get()) is not None:
                sock.sendall(frame(AUDIO, data))
            sock.sendall(frame(END))
        except OSError:
            pass  # the read loop reports a lost connection

    audio = dict(samplerate=24000, blocksize=FRAME_SAMPLES, channels=1, dtype="float32")
    sender = threading.Thread(target=send, daemon=True)
    sender.start()
    answered, late = 0, False
    try:
        with (
            sd.RawInputStream(callback=on_mic, **audio),
            sd.RawOutputStream(callback=on_speaker, **audio),
        ):
            print("Connected. Talk, and interrupt it. Ctrl-C hangs up.\n", flush=True)
            while True:
                kind, payload = read_frame(stream)
                if kind == AUDIO:
                    answered += 1
                    speaker.put(payload)
                    model, playback = captured - answered, speaker.qsize()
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
    try:
        import sounddevice as sd
    except ImportError:
        sys.exit("sounddevice is missing. Run this with duplex/venv/bin/python.")
    server = None
    try:
        sock, server = connect(args.host, args.port)
        with sock:
            talk(sock, args.voice, args.prompt, sd)
    except KeyboardInterrupt:
        print("\nCall ended.")
    except (OSError, sd.PortAudioError) as e:
        sys.exit(f"\nERROR: {e}")
    finally:
        if server:
            stop_server(server)


if __name__ == "__main__":
    main()
