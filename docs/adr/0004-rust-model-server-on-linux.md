---
status: accepted
---

# Run PersonaPlex on Linux through a Rust model server

The Linux model server is now a Rust program on Candle, in `server-duplex-rust/`.
It replaces the C++ server on patched moshi.cpp from ADR 0001 and speaks the same TCP protocol on `127.0.0.1:4100`.
We chose it because it is faster, uses less GPU memory, and drops three vendored patches and two C++ forks.

Same recorded speech and q4_k weights on an RTX 3060 Laptop (6 GB):

| | C++ | Rust |
|---|---|---|
| Median time per 80 ms frame | 61 ms | 29 ms |
| GPU memory | 5,676 MiB | 4,918 MiB |
| Voice and prompt load | 4.7 s | 2.3 s |

## Considered Options

- Keep C++: works, but needs the forks and patches, and long calls broke down.
- PyTorch: needs more than 6 GB.
- MLX on Linux: fast enough, but the audio codec ran on the CPU at about 84 ms per frame.

## Consequences

- Both servers broke into nonsense about 5 min 20 s into a call, because the pinned prompt got too far from the call.
- The Rust server moves the prompt forward every 40 s. Two 7.5 minute recorded calls then stayed coherent.
- The same server runs on Apple Silicon through Metal (about 38 ms per frame on an M4 Pro) and replaces the Python MLX server from ADR 0003.
- The build still needs `nvcc`, for Candle's CUDA kernels.
- Only the 8 audio codebooks that are played are generated.
- We own the model code: Candle has no PersonaPlex model.
