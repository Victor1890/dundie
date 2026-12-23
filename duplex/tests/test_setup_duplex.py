"""setup-duplex.sh fails early and clearly, and never trusts a bad download."""

import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "setup-duplex.sh"


def _stub(bin_dir: Path, name: str, body: str = "") -> None:
    path = bin_dir / name
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


def _run(
    tmp_path: Path, tools: dict[str, str], os_name: str = "Linux", **extra_env: str
) -> subprocess.CompletedProcess:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name in (
        "dirname",
        "basename",
        "head",
        "tr",
        "cat",
        "cut",
        "rm",
        "mv",
        "mkdir",
        "sha256sum",
    ):
        (bin_dir / name).symlink_to(shutil.which(name))
    tools = {"uname": f'echo "{os_name}"', **tools}
    for name, body in tools.items():
        _stub(bin_dir, name, body)
    env = {"PATH": str(bin_dir), "DUPLEX_HOME": str(tmp_path / "home"), **extra_env}
    return subprocess.run(
        ["/bin/bash", str(SCRIPT)],
        env=env,
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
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


def test_linux_runs_the_cuda_checks_and_build(tmp_path):
    log = tmp_path / "calls"
    tools = {
        name: f'echo "{name} $*" >> {log}; ' + body
        for name, body in {**FULL, "git": "exit 0"}.items()
    }
    r = _run(tmp_path, {**tools, "curl": "exit 1"})  # stop at the first download
    assert "model files" not in r.stderr and "nvidia-smi" not in r.stderr
    calls = log.read_text()
    assert "nvidia-smi" in calls
    assert "-DGGML_CUDA=ON" in calls
    assert "uv" not in calls and "personaplex-mlx" not in calls


TOKEN = "hf_secret_token_123"


def _linux_curl_log(tmp_path: Path, **env: str) -> list[str]:
    log = tmp_path / "curl.log"
    curl = f'echo "curl $*" >> {log}; cat >> {log}; exit 1'  # stop at the first download
    r = _run(tmp_path, {**FULL, "git": "exit 0", "curl": curl}, **env)
    assert r.returncode != 0
    assert "HF_TOKEN" not in r.stderr
    return log.read_text().splitlines()


def test_linux_sends_token_on_stdin_only(tmp_path):
    lines = _linux_curl_log(tmp_path, HF_TOKEN=TOKEN)
    assert not any(TOKEN in ln for ln in lines if ln.startswith("curl "))
    assert any(ln.startswith("curl -K - ") for ln in lines)
    assert any(f"Bearer {TOKEN}" in ln for ln in lines)


def test_linux_without_token_sends_no_auth(tmp_path):
    lines = _linux_curl_log(tmp_path)
    assert lines and not any("Bearer" in ln or "-K -" in ln for ln in lines)


VOICES_SHA = "8564e9ca7a06ca723b07c3a77c623f0faa5937d04b2647b3a727b06c5ca0b7bb"
PINNED = {
    "model.safetensors": "db1290db583cdaa6cb4de444ed279e0b586ca2a372b41434b07a7461c8c0e2f4",
    "tokenizer-e351c8d8-checkpoint125.safetensors": (
        "09b782f0629851a271227fb9d36db65c041790365f11bbe5d3d59369cf863f50"
    ),
    "tokenizer_spm_32k_3.model": "78d4336533ddc26f9acf7250d7fb83492152196c6ea4212c841df76933f18d2d",
}


def _voices_tgz(path: Path, names: tuple[str, ...] = ("VARF0", "NATM0")) -> None:
    root = path.parent / "pack"
    (root / "voices").mkdir(parents=True)
    for n in names:
        (root / "voices" / f"{n}.pt").write_text(n)
    subprocess.run(["tar", "-czf", str(path), "-C", str(root), "voices"], check=True)


def _darwin(
    tmp_path: Path,
    bad_hash: bool = False,
    tgz: Path | None = None,
    voices_bad_hash: bool = False,
    **env,
):
    """Run the script as on a Mac: stubs log each call; shasum reports the pinned hash."""
    log = tmp_path / "calls"
    cases = "\n".join(f"*/{f}.part|*/{f}) echo {h};;" for f, h in PINNED.items())
    cases += f"\n*/voices.tgz.part|*/voices.tgz) echo {VOICES_SHA};;"
    if voices_bad_hash:
        cases = cases.replace(VOICES_SHA, "0" * 64)
    if bad_hash:
        cases = "*) echo " + "0" * 64 + ";;"
    tools = {
        "uname": 'case "$1" in -m) echo arm64;; *) echo Darwin;; esac',
        "git": f'echo "git $*" >> {log}',
        "uv": f'echo "uv $*" >> {log}',
        "curl": (
            f'echo "curl $*" >> {log}; cat >> {log}; '
            'while [ $# -gt 0 ]; do if [ "$1" = -o ]; then case "$2" in '
            f'*voices.tgz.part) cp "{tgz}" "$2";; *) echo x > "$2";; esac; fi; shift; done'
        ),
        "shasum": f'case "$3" in\n{cases}\nesac',
    }
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    # A Mac has no sha256sum, so the script must fall back to shasum.
    for name in (
        "dirname",
        "basename",
        "head",
        "tr",
        "cat",
        "cut",
        "rm",
        "mv",
        "mkdir",
        "tar",
        "cp",
    ):
        (bin_dir / name).symlink_to(shutil.which(name))
    for name, body in tools.items():
        _stub(bin_dir, name, body)
    r = subprocess.run(
        ["/bin/bash", str(SCRIPT)],
        env={"PATH": str(bin_dir), "DUPLEX_HOME": str(tmp_path / "home"), **env},
        capture_output=True,
        text=True,
    )
    return r, log


def test_darwin_runs_mlx_steps_in_order_without_cuda(tmp_path):
    tgz = tmp_path / "v.tgz"
    _voices_tgz(tgz)
    r, log = _darwin(tmp_path, tgz=tgz, HF_TOKEN=TOKEN)
    assert r.returncode == 0, r.stderr
    calls = log.read_text()
    # No nvidia-smi or nvcc is on PATH: a CUDA check would have died.
    marks = [
        f"uv venv --clear --python 3.12 {SCRIPT.parents[1] / 'venv'}",
        "checkout -q -f 71a4445ddeee219f8ebc0e38bfbb9f46d73dbb2b",
        "apply " + str(SCRIPT.parents[1] / "mlx/patches/0001-"),
        "uv pip install",
        "curl -K - -fL",
    ]
    at = [calls.index(m) for m in marks]
    assert at == sorted(at)
    assert calls.count(" apply ") == 3


def test_darwin_token_never_leaks(tmp_path):
    tgz = tmp_path / "v.tgz"
    _voices_tgz(tgz)
    r, log = _darwin(tmp_path, tgz=tgz, HF_TOKEN=TOKEN)
    assert r.returncode == 0, r.stderr
    assert TOKEN not in r.stdout + r.stderr
    lines = log.read_text().splitlines()
    assert not any(TOKEN in ln for ln in lines if ln.startswith(("curl ", "git ", "uv ")))
    assert any(f"Bearer {TOKEN}" in ln for ln in lines)  # only on curl's stdin


def test_darwin_checksum_mismatch_deletes_and_fails(tmp_path):
    r, _ = _darwin(tmp_path, bad_hash=True, HF_TOKEN=TOKEN)
    assert r.returncode != 0 and "checksum mismatch" in r.stderr
    assert not (tmp_path / "home/mlx/weights/model.safetensors").exists()


def test_darwin_extracts_voices(tmp_path):
    tgz = tmp_path / "v.tgz"
    _voices_tgz(tgz, tuple(f"V{i}" for i in range(18)))
    r, _ = _darwin(tmp_path, tgz=tgz, HF_TOKEN=TOKEN)
    assert r.returncode == 0, r.stderr
    got = sorted((tmp_path / "home/mlx/weights/voices_cpu").glob("*.pt"))
    assert len(got) == 18


def test_darwin_voices_checksum_mismatch_deletes_and_fails(tmp_path):
    tgz = tmp_path / "v.tgz"
    _voices_tgz(tgz)
    r, _ = _darwin(tmp_path, tgz=tgz, voices_bad_hash=True, HF_TOKEN=TOKEN)
    assert r.returncode != 0 and "checksum mismatch" in r.stderr
    assert not (tmp_path / "home/mlx/weights/voices.tgz").exists()
    assert not (tmp_path / "home/mlx/weights/voices_cpu").exists()


@pytest.mark.parametrize("bad", ["/abs.pt", "../up.pt", "voices/../../up.pt"])
def test_darwin_unsafe_archive_entry_extracts_nothing(tmp_path, bad):
    tgz = tmp_path / "v.tgz"
    py = (
        "import tarfile,io,sys;t=tarfile.open(sys.argv[1],'w:gz');"
        "i=tarfile.TarInfo(sys.argv[2]);i.size=1;t.addfile(i,io.BytesIO(b'x'));t.close()"
    )
    subprocess.run(["python3", "-c", py, str(tgz), bad], check=True)
    r, _ = _darwin(tmp_path, tgz=tgz, HF_TOKEN=TOKEN)
    assert r.returncode != 0 and "unsafe path" in r.stderr
    assert not (tmp_path / "home/mlx/weights/voices_cpu").exists()
    assert not (tmp_path / "up.pt").exists()


def test_darwin_always_downloads_from_the_mirror(tmp_path):
    # bad_hash stops the run at the first download; no token is set.
    r, log = _darwin(tmp_path, bad_hash=True, PERSONAPLEX_WEIGHTS_REPO="nvidia/personaplex-7b-v1")
    calls = log.read_text()
    assert "HF_TOKEN" not in r.stderr
    assert "huggingface.co/kp-forks/personaplex-7b-v1/" in calls
    assert "nvidia/personaplex-7b-v1" not in calls


def test_mlx_patches_apply_to_pinned_commit(tmp_path):
    src = tmp_path / "src"
    src.mkdir()

    def git(*a):
        return subprocess.run(["git", "-C", str(src), *a], check=True, capture_output=True)

    git("init", "-q")
    git("remote", "add", "origin", "https://github.com/Acelogic/personaplex-mlx")
    try:
        git("fetch", "-q", "--depth", "1", "origin", "71a4445ddeee219f8ebc0e38bfbb9f46d73dbb2b")
    except subprocess.CalledProcessError:
        pytest.skip("no network")
    git("checkout", "-q", "FETCH_HEAD")
    for patch in sorted((SCRIPT.parents[1] / "mlx/patches").glob("*.patch")):
        git("apply", str(patch))


LOADER = SCRIPT.parent / "load-env.sh"


def _load(tmp_path: Path, content: str, probe: str, **env: str) -> str:
    f = tmp_path / "vars"
    f.write_text(content)
    r = subprocess.run(
        ["/bin/bash", "-c", f'source "{LOADER}"; load_env_file "{f}"; printf %s "{probe}"'],
        env={"PATH": os.environ["PATH"], **env},
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stderr
    return r.stdout


@pytest.mark.parametrize(
    ("line", "want"),
    [
        ("A=plain", "plain"),
        ("export A=plain", "plain"),
        ('A="two words"', "two words"),
        ("A='single'", "single"),
        ("A=hf_x # note", "hf_x"),
        ("A=a=b", "a=b"),
        ("  A = spaced", "spaced"),
    ],
)
def test_env_file_parses_lines(tmp_path, line, want):
    assert _load(tmp_path, f"# c\n\n{line}\n", "$A") == want


def test_env_file_never_executes_values(tmp_path):
    marker = tmp_path / "pwned"
    assert _load(tmp_path, f"A=$(touch {marker})\n", "$A") == f"$(touch {marker})"
    assert not marker.exists()


def test_env_file_does_not_override_real_env(tmp_path):
    assert _load(tmp_path, "A=file\n", "$A", A="shell") == "shell"
    assert _load(tmp_path, "A=file\n", "$A", A="") == ""


def test_env_file_missing_is_fine(tmp_path):
    r = subprocess.run(
        ["/bin/bash", "-c", f'source "{LOADER}"; load_env_file "{tmp_path}/none"'],
        capture_output=True,
    )
    assert r.returncode == 0


def test_setup_duplex_reads_token_from_env_file(tmp_path):
    f = tmp_path / "vars"
    f.write_text(f"HF_TOKEN={TOKEN}\n")
    lines = _linux_curl_log(tmp_path, DUNDIE_ENV_FILE=str(f))
    assert any(f"Bearer {TOKEN}" in ln for ln in lines)
