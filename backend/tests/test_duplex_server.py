"""Model server wire protocol, tested against a fake engine (no model, no GPU)."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

SERVER_DIR = Path(__file__).resolve().parents[1] / "duplex" / "server"
RUN_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "run-duplex.sh"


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


def test_run_script_without_setup_says_so(tmp_path):
    env = {"PATH": os.environ["PATH"], "DUPLEX_HOME": str(tmp_path)}
    r = subprocess.run(["/bin/bash", str(RUN_SCRIPT)], env=env, capture_output=True, text=True)
    assert r.returncode != 0
    assert "setup-duplex.sh" in r.stderr or "NVIDIA" in r.stderr
