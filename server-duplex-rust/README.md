# Dundie model server (Linux)

PersonaPlex, full duplex, on `127.0.0.1:4100`. The [backend](../backend/README.md) relays each call to it.

- It is a Rust program on Candle with CUDA ([ADR 0004](../docs/adr/0004-rust-model-server-on-linux.md)).
- macOS uses [`duplex/`](../duplex/README.md) instead.

## Requirements

- NVIDIA GPU with 6 GB and a driver
- CUDA toolkit (`nvcc` on `PATH`)
- Rust 1.88 or newer ([rustup](https://rustup.rs))
- `curl`, `sha256sum`
- PipeWire with `pactl`, `parec` and `pacat`, for `talk` only

## Setup

```bash
# from the server-duplex-rust/ directory
cp .env.example .env       # optional
scripts/setup-duplex.sh
```

- It builds the server into `target/`.
- It downloads about 5 GB of pinned model files and checks each against a pinned sha256.
- The weights are under the NVIDIA Open Model License. This repo does not redistribute them.
- The build uses the CUDA 13.4 driver bindings, tested with CUDA 13.5. Set `CUDARC_CUDA_VERSION` for another version.

## Run

```bash
# from the server-duplex-rust/ directory
scripts/run-duplex.sh
```

The server holds one conversation at a time.

## Talk to it without the backend

```bash
# from the server-duplex-rust/ directory; Ctrl-C hangs up
scripts/run-duplex.sh talk
```

- It uses the running server. If none is up, it starts one and stops it after the call.
- PipeWire's echo canceller runs during the call, so the model does not hear itself on speakers.
- It prints the model's words, and `[late: ...]` when the call falls 400 ms behind.
- `--voice`, `--prompt`, `--mic` and `--speaker` change the call.

## Settings

- The scripts read `.env` in this folder. The file is parsed, never executed.
- A variable set in your shell wins over the file.
- The variables, and what the backend must match, are in the [contract table](../duplex/README.md#env-port-and-voice-contract).
- Setup downloads the `VARF0` voice only.
- The server listens on `127.0.0.1` only. From another machine, forward the port:

```bash
# on the backend machine; DUPLEX_HOST stays unset
ssh -L 4100:127.0.0.1:4100 user@gpu-box
```

## Test

```bash
# from the server-duplex-rust/ directory; no GPU or weights needed
cargo test --no-default-features
```

Two tests skip unless these point at real files:

| Variable | File |
| --- | --- |
| `DUPLEX_CODEC` | `tokenizer-e351c8d8-checkpoint125.safetensors` |
| `DUPLEX_TOKENIZER` | `tokenizer_spm_32k_3.model` |
| `DUPLEX_TOKENIZER_CASES` | One case per line: text, a tab, the token ids from `spm_encode` |

The wire protocol is in [the spec](../docs/specs/personaplex-integration.md), section 4.
