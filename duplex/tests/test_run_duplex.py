"""run-duplex.sh picks the CUDA or MLX path by uname and fails with the setup command."""

import shutil
import stat
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "run-duplex.sh"
WEIGHTS = (
    "model.safetensors",
    "tokenizer-e351c8d8-checkpoint125.safetensors",
    "tokenizer_spm_32k_3.model",
)


def _stub(path: Path, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


def _run(tmp_path: Path, os_name: str, extra: dict[str, str] | None = None, script: Path = SCRIPT):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    _stub(bin_dir / "uname", f'echo "{os_name}"')
    for name in ("dirname", "cat"):
        if not (bin_dir / name).is_symlink():
            (bin_dir / name).symlink_to(Path("/usr/bin") / name)
    env = {
        "PATH": str(bin_dir),
        "DUPLEX_HOME": str(tmp_path / "home"),
        "DUPLEX_MLX_VENV": str(tmp_path / "venv"),
        **(extra or {}),
    }
    return subprocess.run(
        ["/bin/bash", str(script)], env=env, capture_output=True, text=True, timeout=30
    )


def _install_mlx(
    home: Path, weights: tuple[str, ...] = WEIGHTS, voices: tuple[str, ...] = ("VARF0",)
) -> None:
    _stub(home.parent / "venv/bin/python", 'echo "ran $@"; echo "dir=$PERSONAPLEX_WEIGHTS_DIR"')
    (home / "mlx/src").mkdir(parents=True, exist_ok=True)
    for name in weights:
        (home / "mlx/weights").mkdir(parents=True, exist_ok=True)
        (home / "mlx/weights" / name).write_text("x")
    if voices:
        (home / "mlx/weights/voices_cpu").mkdir(exist_ok=True)
        for v in voices:
            (home / "mlx/weights/voices_cpu" / f"{v}.pt").write_text("x")


def test_linux_without_gpu_still_fails(tmp_path):
    r = _run(tmp_path, "Linux")
    assert r.returncode != 0 and "NVIDIA GPU" in r.stderr


def test_linux_never_looks_for_the_mlx_venv(tmp_path):
    _install_mlx(tmp_path / "home")
    r = _run(tmp_path, "Linux")
    assert "NVIDIA GPU" in r.stderr and "mlx" not in r.stderr


def test_darwin_missing_venv_names_setup_command(tmp_path):
    r = _run(tmp_path, "Darwin")
    assert r.returncode != 0
    assert "duplex/scripts/setup-duplex.sh" in r.stderr and "NVIDIA" not in r.stderr


def test_darwin_missing_weights_names_setup_command(tmp_path):
    _install_mlx(tmp_path / "home", WEIGHTS[:2])
    r = _run(tmp_path, "Darwin")
    assert r.returncode != 0
    assert "tokenizer_spm_32k_3.model" in r.stderr and "duplex/scripts/setup-duplex.sh" in r.stderr


def test_darwin_starts_server_on_port(tmp_path):
    _install_mlx(tmp_path / "home")
    r = _run(tmp_path, "Darwin", {"DUPLEX_PORT": "4123"})
    assert r.returncode == 0, r.stderr
    assert "server.py --port 4123" in r.stdout
    assert f"dir={tmp_path / 'home' / 'mlx' / 'weights'}" in r.stdout


def test_darwin_missing_voice_names_setup_command(tmp_path):
    _install_mlx(tmp_path / "home", voices=())
    r = _run(tmp_path, "Darwin")
    assert r.returncode != 0
    assert "voices_cpu/VARF0.pt" in r.stderr and "duplex/scripts/setup-duplex.sh" in r.stderr


def test_darwin_checks_the_configured_voice(tmp_path):
    _install_mlx(tmp_path / "home", voices=("VARF0",))
    r = _run(tmp_path, "Darwin", {"DUPLEX_VOICE": "NATM1"})
    assert r.returncode != 0 and "voices_cpu/NATM1.pt" in r.stderr


def test_default_home_and_venv_are_under_duplex(tmp_path):
    # Run a copy: the default home of the real script may hold a set-up model server.
    copy = tmp_path / "duplex"
    shutil.copytree(SCRIPT.parent, copy / "scripts")
    env = {"DUPLEX_HOME": "", "DUPLEX_MLX_VENV": ""}
    r = _run(tmp_path, "Darwin", env, copy / "scripts" / SCRIPT.name)
    assert str(copy / "venv/bin/python") in r.stderr
    _stub(copy / "venv/bin/python", "")
    r = _run(tmp_path, "Darwin", env, copy / "scripts" / SCRIPT.name)
    assert str(copy / ".cache" / "dundie-duplex" / "mlx") in r.stderr
