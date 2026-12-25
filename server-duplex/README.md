# Dundie model server (Linux and macOS)

PersonaPlex, full duplex, on `127.0.0.1:4100`. The [backend](../backend/README.md) relays each call to it.

- It is a Rust program on Candle, with CUDA on Linux ([ADR 0004](../docs/adr/0004-rust-model-server-on-linux.md)) and Metal on macOS.

## Requirements

- Rust 1.88 or newer ([rustup](https://rustup.rs))
- `curl`, `sha256sum`
- Linux: NVIDIA GPU with 6 GB and a driver, and the CUDA toolkit (`nvcc` on `PATH`)
- Linux, for `talk` only: PipeWire with `pactl`, `parec` and `pacat`
- macOS: Apple Silicon

## Setup

```bash
# from the server-duplex/ directory
cp .env.example .env       # optional
scripts/setup.sh
```

- It checks the machine and builds the server into `target/`, with CUDA on Linux or Metal on macOS.
- It downloads about 5 GB of pinned model files and checks each against a pinned sha256.
- The weights are under the NVIDIA Open Model License. This repo does not redistribute them.
- On Linux the build uses the CUDA 13.4 driver bindings, tested with CUDA 13.5. Set `CUDARC_CUDA_VERSION` for another version.

## Run

```bash
# from the server-duplex/ directory
scripts/start.sh
```

The server holds one conversation at a time.

Once the model is loaded, it prints the OS, the GPU, the memory in use and the model:

- `Memory`: main memory held by the server, and the machine's total.
- `VRAM` (NVIDIA): memory in use on the whole card, other programs included.
- `Unified` (macOS): the part of `Memory` that the GPU uses. Do not add the two: Apple Silicon has no separate VRAM.
- A call can use more than these startup numbers. A value that cannot be read shows as `unknown`.
- `Text` and `Audio`: how the model picks its words and its voice. The values are constants in `src/model.rs`.

## Talk to it without the backend (Linux)

```bash
# from the server-duplex/ directory; Ctrl-C hangs up
scripts/start.sh talk
```

- It uses the running server. If none is up, it starts one and stops it after the call.
- PipeWire's echo canceller runs during the call, so the model does not hear itself on speakers.
- It prints the model's words, and `[late: ...]` when the call falls 400 ms behind.
- `--voice`, `--prompt`, `--mic` and `--speaker` change the call.

## Settings

- The scripts read `.env` in this folder. The file is parsed, never executed.
- A variable set in your shell wins over the file.
- The backend reads `backend/.env`. A changed port or voice goes in both files.
- `HF_TOKEN` goes to `curl` on stdin, never as an argument.
- Setup downloads the `VARF0` voice only.
- The server listens on `127.0.0.1` only. From another machine, forward the port:

```bash
# on the backend machine; DUPLEX_HOST stays unset
ssh -L 4100:127.0.0.1:4100 user@gpu-box
```

This table is the only copy of the contract between the server and the backend:

| Variable | Read by | Default | Meaning |
| --- | --- | --- | --- |
| `DUPLEX_PORT` | backend, `start.sh` | `4100` | Server port. Same value on both sides |
| `DUPLEX_VOICE` | backend, `start.sh` | `VARF0` | Voice name. The backend sends it when a call starts |
| `DUPLEX_HOST` | backend | `127.0.0.1` | Address the backend connects to |
| `DUPLEX_HOME` | `setup.sh`, `start.sh` | `.cache` in this folder | Model files |
| `HF_TOKEN` | `setup.sh` | unset | Optional. Helps with Hugging Face rate limits |
| `DUNDIE_ENV_FILE` | `setup.sh`, `start.sh` | `.env` in this folder | Env file to load |

## Test

```bash
# from the server-duplex/ directory; no GPU or weights needed
cargo test --no-default-features
cargo test --no-default-features --features metal   # on a Mac: also checks Metal against the CPU
```

Two tests skip unless these point at real files:

| Variable | File |
| --- | --- |
| `DUPLEX_CODEC` | `tokenizer-e351c8d8-checkpoint125.safetensors` |
| `DUPLEX_TOKENIZER` | `tokenizer_spm_32k_3.model` |
| `DUPLEX_TOKENIZER_CASES` | One case per line: text, a tab, the token ids from `spm_encode` |

The wire protocol is in [the spec](../docs/specs/personaplex-integration.md), section 4.
