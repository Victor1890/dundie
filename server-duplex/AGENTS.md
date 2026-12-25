# AGENTS.md

Context for AI coding agents working in `server-duplex/`, the PersonaPlex model server for Linux and macOS.

Setup, use and the env/port/voice contract: `README.md`. Do not copy them here or to `backend/`.

## Rules

- NEVER read `.env`; key names live in `.env.example`.
- Keep `Cargo.lock`, every model revision and every file sha256 pinned.
- `scripts/load-env.sh` parses env files and never sources them.
- The server and the backend relay speak one TCP protocol. Change both together.
- Run all model work on the thread that loaded the model. A CUDA context belongs to one thread.
- Keep the voice and prompt close behind the call (`prompt_shift`). Too far away, the model talks nonsense.
- Tests live in `tests/`. Never write test code in `src/`; make an item `pub` when a test needs it.
- Tests stay hermetic: no GPU, no weights. Only the `metal` feature's test uses a GPU.

## Commands

```bash
scripts/setup.sh                 # build + models
scripts/start.sh                 # server on 127.0.0.1:4100
scripts/start.sh talk            # Linux: terminal call; starts the server if it is down
cargo test --no-default-features
cargo clippy --no-default-features --all-targets -- -D warnings && cargo fmt --check
```

## Layout

```
server-duplex/
├── scripts/          setup.sh (runs setup-linux.sh or setup-macos.sh), start.sh, load-env.sh,
│                     talk.rs (terminal call, a hand tool without tests)
├── src/
│   ├── lib.rs        the modules, public for `tests/`
│   ├── main.rs       flags
│   ├── server.rs     TCP protocol, one call at a time
│   ├── model.rs      transformer, sampling, token schedule
│   ├── codec.rs      Mimi audio codec loading
│   ├── gguf.rs       voice files
│   └── tokenizer.rs  prompt tokenizer
└── tests/
    ├── server.rs, model.rs, codec.rs, tokenizer.rs    one per source file
    ├── setup.rs, run.rs, load_env.rs    script tests
    └── common/       sandbox with stubbed tools, for the script tests
```

## Documentation hygiene

If you change behavior that is documented, update `README.md` and this file in the same change.
