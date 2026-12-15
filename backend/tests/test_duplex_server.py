"""Model server wire protocol, tested against a fake engine (no model, no GPU)."""

import shutil
import subprocess
from pathlib import Path

import pytest

SERVER_DIR = Path(__file__).resolve().parents[1] / "duplex" / "server"


@pytest.mark.skipif(shutil.which("g++") is None, reason="g++ not installed")
def test_protocol_against_fake_engine(tmp_path):
    exe = tmp_path / "serve_test"
    build = subprocess.run(
        ["g++", "-std=c++20", "-pthread", str(SERVER_DIR / "serve_test.cpp"), "-o", str(exe)],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr
    run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    assert run.stdout.strip() == "ok"
