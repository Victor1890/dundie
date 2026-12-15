"""setup-duplex.sh fails early and clearly, and never trusts a bad download."""

import os
import shutil
import stat
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "setup-duplex.sh"


def _stub(bin_dir: Path, name: str, body: str = "") -> None:
    path = bin_dir / name
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


def _run(tmp_path: Path, tools: dict[str, str]) -> subprocess.CompletedProcess:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name in ("dirname", "head", "tr", "cat", "cut", "rm", "sha256sum"):
        (bin_dir / name).symlink_to(shutil.which(name))
    for name, body in tools.items():
        _stub(bin_dir, name, body)
    env = {"PATH": str(bin_dir), "DUPLEX_HOME": str(tmp_path / "home")}
    return subprocess.run(
        ["/bin/bash", str(SCRIPT)], env=env, capture_output=True, text=True
    )


FULL = {
    "nvidia-smi": "echo 6144",
    "nvcc": "",
    "cmake": "",
    "git": "exit 1",
    "curl": "",
}


def test_missing_gpu(tmp_path):
    r = _run(tmp_path, {k: v for k, v in FULL.items() if k != "nvidia-smi"})
    assert r.returncode != 0 and "nvidia-smi" in r.stderr


def test_small_gpu(tmp_path):
    r = _run(tmp_path, {**FULL, "nvidia-smi": "echo 4096"})
    assert r.returncode != 0 and "6 GB" in r.stderr


def test_missing_nvcc(tmp_path):
    r = _run(tmp_path, {k: v for k, v in FULL.items() if k != "nvcc"})
    assert r.returncode != 0 and "nvcc" in r.stderr


def test_missing_cmake(tmp_path):
    r = _run(tmp_path, {k: v for k, v in FULL.items() if k != "cmake"})
    assert r.returncode != 0 and "cmake" in r.stderr


def test_license_notice_prints_before_any_download(tmp_path):
    # git stub fails, so the run stops at the first download step.
    r = _run(tmp_path, FULL)
    assert r.returncode != 0
    assert "NVIDIA Open Model License" in r.stdout


def test_wrong_checksum_removes_file_and_fails(tmp_path):
    f = tmp_path / "model.gguf"
    f.write_text("not the model")
    r = subprocess.run(
        ["bash", "-c", f'source "{SCRIPT}"; verify_sha256 "{f}" {"0" * 64}'],
        env={**os.environ, "DUPLEX_HOME": str(tmp_path)},
        capture_output=True,
        text=True,
    )
    assert r.returncode != 0 and "checksum mismatch" in r.stderr
    assert not f.exists()


def test_right_checksum_passes(tmp_path):
    f = tmp_path / "x"
    f.write_text("hello\n")
    want = "5891b5b522d5df086d0ff0b110fbd9d21bb4fc7163af34d08286a2e846f6be03"
    r = subprocess.run(
        ["bash", "-c", f'source "{SCRIPT}"; verify_sha256 "{f}" {want}'],
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0 and f.exists()
