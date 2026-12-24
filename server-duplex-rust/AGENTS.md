# AGENTS.md

Context for AI coding agents working in `server-duplex-rust/`, the PersonaPlex model server for Linux.

Setup and use: `README.md`. The env/port/voice contract: `../duplex/README.md`. Do not copy them here.

## Rules

- NEVER read `.env`; key names live in `.env.example`.
- Keep `Cargo.lock`, every model revision and every file sha256 pinned.
- `scripts/load-env.sh` parses env files and never sources them. `duplex/scripts/` has the same file; change both.
- The Rust and MLX servers speak one TCP protocol. Change both together with the backend relay.
- Run all model work on the thread that loaded the model. A CUDA context belongs to one thread.
- Keep the voice and prompt close behind the call (`prompt_shift`). Too far away, the model talks nonsense.
- Tests stay hermetic: no GPU, no weights.

## Commands

```bash
scripts/setup-duplex.sh          # build + models
scripts/run-duplex.sh            # server on 127.0.0.1:4100
scripts/run-duplex.sh talk       # terminal call; starts the server if it is down
cargo test --no-default-features
cargo clippy --no-default-features --all-targets -- -D warnings && cargo fmt --check
```

## Layout

```
server-duplex-rust/
├── scripts/          setup-duplex.sh, run-duplex.sh, load-env.sh
├── src/
│   ├── main.rs       flags
│   ├── server.rs     TCP protocol, one call at a time
│   ├── model.rs      transformer, sampling, token schedule
│   ├── codec.rs      Mimi audio codec loading
│   ├── gguf.rs       voice files
│   ├── tokenizer.rs  prompt tokenizer
│   └── talk.rs       terminal client with echo cancellation
└── tests/            script tests
```

## Documentation hygiene

If you change behavior that is documented, update `README.md` and this file in the same change.
