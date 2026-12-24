"""talk.py against a scripted server and fake audio devices (no microphone, no model)."""

import importlib.util
import json
import socket
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "talk.py"
spec = importlib.util.spec_from_file_location("duplex_talk", SCRIPT)
assert spec and spec.loader
talk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(talk)

MIC = b"\1" * talk.FRAME_BYTES
REPLY = b"\2" * talk.FRAME_BYTES


class FakeMic:
    def __init__(self, callback, **_):
        self.callback = callback

    def __enter__(self):
        for _ in range(6):
            self.callback(MIC, talk.FRAME_SAMPLES, None, None)

    def __exit__(self, *_):
        pass


class FakeSpeaker:
    played: list[bytes] = []

    def __init__(self, callback, **_):
        self.callback = callback

    def __enter__(self):
        pass

    def __exit__(self, *_):
        out = bytearray(talk.FRAME_BYTES)
        for _ in range(2):
            self.callback(out, talk.FRAME_SAMPLES, None, None)
            self.played.append(bytes(out))


def test_call_sends_mic_plays_reply_prints_words_and_reports_lag(capsys):
    client, server = socket.socketpair()
    got = []

    def serve():
        stream = server.makefile("rb")
        got.append(talk.read_frame(stream))
        server.sendall(talk.frame(talk.READY))
        got.extend(talk.read_frame(stream) for _ in range(6))
        server.sendall(talk.frame(talk.AUDIO, REPLY) + talk.frame(talk.TEXT, b" hello"))
        server.sendall(talk.frame(talk.ERROR, b"boom"))
        got.append(talk.read_frame(stream))

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    sd = SimpleNamespace(RawInputStream=FakeMic, RawOutputStream=FakeSpeaker)
    with client, server:
        client.settimeout(5)
        with pytest.raises(ConnectionError, match="boom"):
            talk.talk(client, "VARF0", "Be Eimy.", sd)
        thread.join(5)

    assert json.loads(got[0][1]) == {"voice": "VARF0", "prompt": "Be Eimy."}
    assert got[1:] == [(talk.AUDIO, MIC)] * 6 + [(talk.END, b"")]
    assert FakeSpeaker.played == [REPLY, bytes(talk.FRAME_BYTES)]  # then silence
    out = capsys.readouterr().out
    assert " hello" in out and "[late: model 400 ms, playback 80 ms]" in out


def fake_server(tmp_path, monkeypatch, body):
    script = tmp_path / "run"
    script.write_text(f"#!{sys.executable}\nimport os, socket, time\n{body}\n")
    script.chmod(0o755)
    monkeypatch.setattr(talk, "RUN_SERVER", script)
    monkeypatch.setattr(talk, "SERVER_LOG", tmp_path / "log")
    with socket.create_server(("127.0.0.1", 0)) as s:
        return s.getsockname()[1]


def test_connect_starts_a_server_only_when_none_is_up(tmp_path, monkeypatch):
    body = 's = socket.create_server(("127.0.0.1", int(os.environ["DUPLEX_PORT"])))\ntime.sleep(60)'
    port = fake_server(tmp_path, monkeypatch, body)
    sock, server = talk.connect("127.0.0.1", port)
    try:
        again, second = talk.connect("127.0.0.1", port)
        assert server and second is None
        again.close()
    finally:
        sock.close()
        talk.stop_server(server)
    assert server.poll() is not None


def test_connect_reports_a_server_that_fails_to_start(tmp_path, monkeypatch):
    port = fake_server(tmp_path, monkeypatch, 'raise SystemExit("weights missing")')
    with pytest.raises(ConnectionError, match="weights missing"):
        talk.connect("127.0.0.1", port)
