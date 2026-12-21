# Can PersonaPlex 7B q4_k run full duplex in real time on an M4 Pro (24 GB)?

Issue: #131. Verdict: **needs-a-benchmark** (not no-go; not go). Nothing was built or run. Sizes are measured from Hugging Face; everything marked ESTIMATE is arithmetic or analogy, not a measurement.

## Memory

Files (Hugging Face tree API, pinned repos in `backend/scripts/setup-duplex.sh`):
- `Codes4Fun/personaplex-7b-v1-q4_k-GGUF` `model-q4_k.gguf`: 4,709,929,856 B (4.71 GB)
- `Codes4Fun/moshi-common` `mimi-e351c8d8-125.gguf`: 347,236,032 B (0.35 GB)
- `voices/VARF0.gguf`: 557,504 B (0.56 MB)
- Total weights: about 5.06 GB.

Model shape (`personaplex-config.json`): dim 4096, 32 layers, `context` 3000, depformer dim 1024 x 6 layers, 16 codebooks.

- KV cache ESTIMATE: 32 layers x 2 (K,V) x 3000 x 4096 x 4 B (F32 cache) = about 3.1 GB at the default context.
- Cross-check: the repo's heuristic in `backend/duplex/server/main.cpp` (about 4990 MB fixed + 0.758 MB per context frame) gives about 7.3 GB at context 3000. moshi.cpp README says sts q4_k "consumes less than 8gb of vram".
- ESTIMATE: 7.3 to 8 GB for the model server.
- Companions (ESTIMATE, unsourced): FastAPI relay under 1 GB; faster-whisper on CPU 1 to 2 GB; macOS 4 to 5 GB.
- Total ESTIMATE: about 14 to 16 GB of 24 GB. Fits.
- Metal caps GPU allocations at `recommendedMaxWorkingSetSize`, usually about 2/3 to 3/4 of RAM (ESTIMATE, about 16 to 18 GB). The 8 GB server fits under it.
- The `main.cpp` context heuristic is CUDA-6GB-shaped and is skipped on Metal, so context stays at the config default 3000 (see `docs/research/metal-moshi-cpp.md` B2). Use `-c` to shrink KV if needed.

## Speed

Required: Mimi runs at 12.5 Hz, so 80 ms per frame, 12.5 fps minimum (Kyutai moshi README; moshi.cpp README: "anything below that would not work for real time").

Bandwidth ceiling (ESTIMATE):
- M4 Pro memory bandwidth 273 GB/s (llama.cpp Apple Silicon discussion #4167).
- Each frame reads roughly the whole 4.71 GB model once: temporal transformer plus per-step depformer weights (`depformer_weights_per_step: true`).
- Pure ceiling: 273 / 4.71 = about 58 fps.
- Measured llama.cpp Metal reference, 7B Q4_0 (3.56 GB), M4 Pro: tg128 49.6 t/s (16-core GPU), 50.7 t/s (20-core GPU). That is about 177 to 181 GB/s effective, about 65% of peak. Applied to 4.71 GB: about 37 fps. Q4_K kernels are usually somewhat slower than Q4_0 (the discussion has no Q4_K_M M4 Pro row). ESTIMATE 30 to 37 fps if purely bandwidth bound.

Reality check against moshi.cpp's own measured table (README "Benchmarks", same q4_k sts workload):
- RTX 4060 (about 272 GB/s, same as M4 Pro): 17.85 fps linux, 13.44 fps win11.
- RTX 3060: 17.82 linux. RTX 2070: 19.49 linux. GTX 1070: 6.94 (below real time).
- Vulkan: Radeon 8060S 15.5 fps; Radeon 890M 5.8 to 6.6 fps (below real time).
- Fps does not scale with bandwidth across these cards, so the pipeline is not purely bandwidth bound: 16 sequential depformer steps, small graphs, Mimi convs, sampling and launch overhead matter. Observed efficiency is roughly 20 to 30% of the bandwidth ceiling on CUDA.
- (NVIDIA card bandwidths are spec values from memory, not fetched; approximate.)
- ESTIMATE for M4 Pro Metal: 12 to 20 fps. Overlaps the 12.5 floor at the low end.

Other signals:
- Kyutai ships MLX int4/int8 Moshi (`kyutai/moshika-mlx-q4`, `model.q4.safetensors` 4.81 GB) and says it was tested on a MacBook Pro M3. No fps or latency given for MLX. Plausibility signal only, and a fallback runtime.
- No Metal, macOS or Apple Silicon numbers in moshi.cpp README; its 4 issues have no Metal data.
- faster-whisper on CPU shares unified memory bandwidth with the GPU (ESTIMATE: small cost, not zero).
- Stock Metal backend and stale fork: `docs/research/metal-moshi-cpp.md` (B5).

## Verdict: needs-a-benchmark

- Memory: go. About 8 GB server, 14 to 16 GB total of 24 GB.
- Speed: unknown, plausibly marginal. The ceiling (about 37 to 58 fps) is comfortable, but CUDA efficiency on the same workload is 20 to 30% of it, which puts an M4 Pro near 12 to 20 fps against a 12.5 floor.
- Benchmark (needs a build, not done here): on the M4 Pro, drop `-DGGML_CUDA=ON`, run `moshi-sts --bench -g -q q4_k` (125 frames, prints fps). Pass at 15 fps or more with faster-whisper running. Below 12.5: try an upstream ggml rebase or MLX.

## Sources

- https://huggingface.co/Codes4Fun/personaplex-7b-v1-q4_k-GGUF (tree, config)
- https://huggingface.co/Codes4Fun/moshi-common (tree)
- https://huggingface.co/kyutai/moshika-mlx-q4 (tree)
- https://huggingface.co/nvidia/personaplex-7b-v1 (model card: 7B, PyTorch, A100/H100, no memory figure)
- https://github.com/Codes4Fun/moshi.cpp at f1fabbd (README benchmarks, memory)
- https://github.com/ggml-org/llama.cpp/discussions/4167 (Apple Silicon table)
- https://github.com/kyutai-labs/moshi (12.5 Hz, 80 ms, MLX)
