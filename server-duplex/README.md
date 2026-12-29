# Dundie model server (Linux and macOS)

PersonaPlex, full duplex, on `127.0.0.1:4100`. The [backend](../backend/README.md) relays each call to it.

- It is a Rust program on Candle, with CUDA on Linux ([ADR 0004](../docs/adr/0004-rust-model-server-on-linux.md)) and Metal on macOS.
- Built without either feature, it runs on the CPU. Only the [Mac image](#docker) does that.

## How it works

One frame is 80 ms: 1,920 float32 samples at 24 kHz. For each frame the server does this:

1. The Mimi codec turns the learner's audio into 8 tokens.
2. The main transformer (32 layers) reads them with Eimy's own last tokens, and picks one text token.
3. A small second transformer (6 layers) picks 8 audio tokens for Eimy's voice.
4. The codec turns those back into sound. The text goes out too when it is part of a word.

- **Start of a call:** the server reads the voice file, then the prompt wrapped in `<system>` tags. Then it answers `ready`.
- **Memory:** the model remembers the last 750 frames (60 s) of the call, plus the voice and prompt, which are never overwritten.
- **Long calls:** the voice and prompt move forward every 40 s. Without that, the model talks nonsense after about 5 minutes.
- **Longest call:** the codec has room for 43 minutes. A call that gets there ends with an error.

## Models

| Model | File | Hugging Face repo |
| --- | --- | --- |
| PersonaPlex 7B, 4-bit (`q4_k`) | `model-q4_k.gguf` (4.4 GB) | `Codes4Fun/personaplex-7b-v1-q4_k-GGUF` |
| Voice `VARF0` | `voices/VARF0.gguf` | same repo |
| Text tokenizer (32k, SentencePiece) | `tokenizer_spm_32k_3.model` | `Codes4Fun/moshi-common` |
| Mimi audio codec | `model.safetensors` (367 MB) | `kyutai/mimi` |

`scripts/setup.sh` holds the pinned revision and sha256 of each file.

How the model picks its next token. Both rows are fixed in `src/model.rs`:

| Output | Temperature | Top-k |
| --- | --- | --- |
| Text (Eimy's words) | 0.7 | 25 |
| Audio (Eimy's voice) | 0.8 | 250 |

Measured speed. A frame must take less than 80 ms:

| Machine | Time per frame | Call start | Memory in a call |
| --- | --- | --- | --- |
| Apple M4 Pro, Metal | 36 ms | 3.2 s | 6.0 GB, shared by CPU and GPU |
| RTX 3060 Laptop, CUDA | ~30 ms | 2.3 s | 4.8 GB on the GPU |

A CPU is not measured yet with the full model. Expect about 10 GB of memory.

## Protocol

Plain TCP. Each message is 1 byte type, 4 bytes big-endian length, then the payload (64 KB at most).

| Type | Name | Sent by | Payload |
| --- | --- | --- | --- |
| 1 | `start` | client | JSON: `voice`, `prompt` |
| 2 | `audio` | both | one frame, 7,680 bytes of float32 little-endian |
| 3 | `end` | client | empty |
| 4 | `ready` | server | empty |
| 5 | `text` | server | a piece of a word; a leading space starts a new word |
| 6 | `busy` | server | empty; another call is running |
| 7 | `error` | server | the message |

- An audio message of the wrong size is skipped.
- A client that sends nothing for 10 s is dropped.
- Code: `src/server.rs` here, `backend/app/call/relay.py` on the other side.

## Requirements

- Rust 1.89 or newer ([rustup](https://rustup.rs))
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
- `scripts/setup.sh models` only downloads. It needs no GPU, Rust or CUDA toolkit.
- It downloads about 5 GB of pinned model files and checks each against a pinned sha256.
- The PersonaPlex weights are under the NVIDIA Open Model License, the Mimi codec under CC BY 4.0. This repo does not redistribute them.
- On Linux the build uses the CUDA 13.4 driver bindings, tested with CUDA 13.5. Set `CUDARC_CUDA_VERSION` for another version.

## Rebuild

First time on a machine: run `scripts/setup.sh` above. It builds the server and downloads the models.

After a code change, build only:

```bash
# from the server-duplex/ directory

# macOS (Apple Silicon, Metal)
cargo build --release --locked --no-default-features --features metal

# Linux (NVIDIA, CUDA)
cargo build --release --locked
```

- CUDA is the default feature, so a Mac build needs both extra flags.
- The program goes to `target/release/server-duplex`, which `scripts/start.sh` runs.
- A running server keeps the old build until you restart it.

## Run

```bash
# from the server-duplex/ directory
scripts/start.sh
```

The server holds one conversation at a time.

Once the model is loaded, it prints the OS, the GPU, the memory in use and the model:

- `Memory`: main memory held by the server, and the machine's total.
- `VRAM` (NVIDIA): memory in use on the whole card, other programs included. It comes from `nvidia-smi`.
- `Unified` (macOS): the part of `Memory` that the GPU uses. Do not add the two: Apple Silicon has no separate VRAM.
- `Now`: the last line updates every 2 s with the server's memory and the GPU memory (`VRAM` or `Unified` above). It shows in a terminal only, never in a log file.
- On a CPU the GPU line says `none`, and there is no `VRAM` or `Unified` line.
- A value that cannot be read shows as `unknown`.
- `Text` and `Audio`: how the model picks its words and its voice. The values are constants in `src/model.rs`.

## Docker

Commands: [Run with Docker](../README.md#run-with-docker).

| | Linux with NVIDIA | Mac |
| --- | --- | --- |
| Compose file | `compose.yaml` | `compose.mac.yaml` |
| Built from | `Dockerfile` | `Dockerfile.mac` |
| Image | `dundie-server-duplex` | `dundie-server-duplex-mac` |
| Runs on | GPU, with CUDA 13.5 | CPU |
| Starts with | `start.sh --host 0.0.0.0` | the program itself, because `start.sh` needs a GPU on Linux |

- Two services use the image: `server-duplex-setup` runs `setup.sh models` and exits, `duplex` runs the server.
- The server listens on the private Docker network only.
- The image holds no model files. They stay in `DUPLEX_HOME`, or `.cache` in this folder, mounted read-only for the server.
- The health check sends `end` and waits for the server to hang up, which it does only once the model is loaded.
- Both images are built with Rust 1.101.0. `talk` is not in them.
- Linux: an image build sees no GPU. `CUDA_COMPUTE_CAP` in the `Dockerfile` names the oldest supported one: `80` is RTX 30.
- Mac: containers cannot use the Apple GPU. The build leaves out CUDA and Metal with `--no-default-features`.
- Mac: the server needs about 10 GB, because Candle keeps a second copy of the weights, arranged for the CPU.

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

- The scripts read `.env` in this folder. The file is parsed, never executed. The Docker image does not hold it.
- A variable set in your shell wins over the file.
- The backend reads `backend/.env`. A changed port or voice goes in both files.
- `HF_TOKEN` goes to `curl` on stdin, never as an argument.
- Setup downloads the `VARF0` voice only.
- The server listens on `127.0.0.1` unless `--host` names another address.
- The server has no login, so do not open it to a real network. From another machine, forward the port:

```bash
# on the backend machine; DUPLEX_HOST stays unset
ssh -L 4100:127.0.0.1:4100 user@gpu-box
```

This table is the only copy of the contract between the server and the backend:

| Variable | Read by | Default | Meaning |
| --- | --- | --- | --- |
| `DUPLEX_PORT` | backend, `start.sh` | `4100` | Server port. Same value on both sides |
| `DUPLEX_VOICE` | backend, `start.sh` | `VARF0` | Voice name. The backend sends it when a call starts |
| `DUPLEX_HOST` | backend | `127.0.0.1` | Address the backend connects to. `compose.yaml` sets it in Docker |
| `DUPLEX_HOME` | `setup.sh`, `start.sh`, both compose files | `.cache` in this folder | Model files |
| `HF_TOKEN` | `setup.sh`, both compose files | unset | Optional. Helps with Hugging Face rate limits |
| `DUNDIE_ENV_FILE` | `setup.sh`, `start.sh` | `.env` in this folder | Env file to load |

## Test

```bash
# from the server-duplex/ directory; no GPU or weights needed
cargo test --no-default-features
cargo test --no-default-features --features metal   # on a Mac: also checks Metal against the CPU
```

Two tests need a real model file and skip without it:

| Test | File | Set this to use another path |
| --- | --- | --- |
| Tokenizer | `tokenizer_spm_32k_3.model`, found in `.cache` after `setup.sh` | `DUPLEX_TOKENIZER` |
| Codec | `mimi/model.safetensors`, never looked for | `DUPLEX_CODEC` (required) |

`tests/tokenizer_cases.json` holds the token ids that Google's SentencePiece gives for sample texts.

The wire protocol is in [the spec](../docs/specs/personaplex-integration.md), section 4.
