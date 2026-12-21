# Does the pinned moshi.cpp + ggml fork run on Apple Silicon (Metal)?

Issue: #130. Verdict: **partial**. The pinned source has a Metal path and no CUDA-only code in the model server or patches. The upstream project does not claim Metal support, and the build script is CUDA-only. Nothing here was built or run; this is a source read.

Pins (from `backend/scripts/setup-duplex.sh`):
- moshi.cpp `f1fabbd14a506076d4d0a9755811598220ee9e13` (https://github.com/Codes4Fun/moshi.cpp)
- ggml fork `8cf09e9cd3c227ecb42aefc544c820b6c63a28f3`, branch `for_moshi` (https://github.com/Codes4Fun/ggml)

## What works on paper

1. The fork is a thin delta over upstream ggml. GitHub compare `ggml-org/ggml:master...Codes4Fun/ggml@8cf09e9` reports it 2 commits ahead and 2713 behind, touching only `src/ggml-cuda/argsort.cu`, `src/ggml-vulkan/ggml-vulkan.cpp`, `src/ggml-vulkan/vulkan-shaders/elu.comp` and `vulkan-shaders-gen.cpp`. The Metal backend is therefore stock upstream Metal as of the fork's base.
2. The fork has `src/ggml-metal/*` and `include/ggml-metal.h`. Its root `CMakeLists.txt` lines 92-99 set `GGML_METAL_DEFAULT ON` and `GGML_BLAS_DEFAULT ON` when `APPLE`; line 231 declares `option(GGML_METAL ...)`; `src/CMakeLists.txt` line 437 has `ggml_add_backend(METAL)`.
3. moshi.cpp picks its device at runtime. `tools/common_ggml.h` `init_ggml()` calls `ggml_backend_load_all()` then `ggml_backend_init_best()` and also creates a CPU backend. It names no vendor. `backend/duplex/server/main.cpp:42,46` reuses it (`init_ggml(ggml, nullptr, 0)`, `moshi_alloc(ggml.backend, ggml.backend_cpu)`).
4. Ops moshi.cpp emits (grep of `src/moshi/**` and `src/moshi.cpp`): `conv_1d`, `conv_transpose_1d`, `pad`, `set_rows`, `argmax`, `elu`, `gelu`, `silu`, `rms_norm`, `soft_max`, `sum_rows`, `get_rows`, `concat`, `clamp`, `arange`, `timestep_embedding`, `cpy`. In the fork's `src/ggml-metal/ggml-metal-device.m` `supports_op`:
   - supported: `CONV_TRANSPOSE_1D`, `ARGMAX`, `RMS_NORM`, `SOFT_MAX`, `SUM_ROWS`, `CONCAT`, `CLAMP`, `IM2COL` (what `conv_1d` lowers to), `TIMESTEP_EMBEDDING`, `ARANGE`, `GET_ROWS`, `CONT`, unary `ELU`/`GELU`.
   - `PAD` is supported only when the left/front paddings are zero. `moshi/modules/conv.h:25` calls `ggml_pad(ctx, x, extra_padding, 0, 0, 0)`: right padding only, so it qualifies.
   - `SET_ROWS` (the KV cache write, `transformer.h:246-247`) needs an F32 source and an F32/F16/BF16/quant destination. The cache tensors are F32.
   - Unsupported ops fall back to CPU through the scheduler, so a gap would cost speed, not correctness.
5. q4_k matmul: `MUL_MAT` is handled in the Metal `supports_op` (line 1092). Upstream Metal has long carried k-quant mat-mul kernels. I did not verify the Q4_K case line by line.
6. The three patches in `backend/duplex/patches/` are backend-neutral. They edit only `src/moshi.cpp`, `src/moshi/modules/transformer.h` and `src/moshi/models/lm.h`: index math for the ring buffer, a codebook loop bound, and C++ destructors. The `delete` calls in 0003 free ggml contexts, not CUDA handles. The "GPU buffers" in its comment are whatever backend buffer is in use.
7. `backend/duplex/server/{main.cpp,serve.h,protocol.h,CMakeLists.txt}` contain no CUDA, NVML or `nvidia` references (grep). Only the memory heuristic in item B2 below is GPU-shaped.

## Blockers and risks

B1. Build script is CUDA-only (`backend/scripts/setup-duplex.sh`; fix needed, small):
- `check_env()` requires `nvidia-smi`, `nvcc`, and `sha256sum`. None exist on a stock Mac (`shasum -a 256` does).
- `build()` configures ggml with `-DGGML_CUDA=ON`. Metal is ON by default on Apple, so dropping the flag on macOS should enable it.
- `MIN_GPU_MIB`/`nvidia-smi` memory gate does not apply.
- `jobs="$(nproc ...|| echo 4)"` already has a fallback.

B2. Memory heuristic is calibrated for a 6 GB CUDA card (`backend/duplex/server/main.cpp:~42-44`):
`ggml.memory_free_mb - 100 < 7264 && >= 5368` then `context = (free - 100 - 4990) * 1000 / 758`. On Metal, ggml reports `free = recommendedMaxWorkingSetSize - currentAllocatedSize` (`ggml-metal-device.m` lines 918-926), which is unified memory minus allocations, not VRAM. On a 16 GB or larger Mac the branch is skipped and `config.context` stays at the config default. Needs a measured check.

B3. No upstream claim of Metal support. moshi.cpp `README.md` (lines 185-199, 335-396) documents and benchmarks CUDA, Vulkan and CPU only; the words Metal, macOS and Apple Silicon do not appear. Its `CMakeLists.txt` has an `APPLE` rpath branch (lines 28-31), so macOS builds are anticipated, but nothing is tested or promised. The README also steers Vulkan users to the fork and others to upstream ggml.

B4. `cmake/FindGGML.cmake` (moshi.cpp) only knows `ggml`, `ggml-base`, `ggml-cpu`, `ggml-cuda`, `ggml-vulkan`, `ggml-hip`. It has no `ggml-metal`. With a non-`BACKEND_DL` shared build, `src/CMakeLists.txt` `ggml_add_backend_library` does `target_link_libraries(ggml PUBLIC ggml-metal)`, so Metal should link transitively. Unverified: whether the dylib is found at run time through `@rpath`. `backend/duplex/server/CMakeLists.txt:20` sets `INSTALL_RPATH` only to `${MOSHI_DIR}/build/bin`. With `-DGGML_BACKEND_DL=ON` the Metal backend becomes a MODULE that `ggml_backend_load_all()` must find next to the binary, and `FindGGML.cmake` would not list it either. Plan on a manual rpath or dylib copy.

B5. Fork is 2713 commits behind upstream. Upstream Metal has moved a lot since; the pinned Metal code may carry bugs fixed later, and moshi's exact graph shapes (long conv_transpose_1d, 7B decode at real time) have no Metal benchmark anywhere. Real-time speed on M-series is unknown. The README's smallest real-time CUDA figure is an RTX 2070 class card; Metal throughput is not documented.

B6. Not checked: `sentencepiece` build flags (`-include cstdint`) are portable; the `ggml_cap.h` capture helper and `tools/` are off (`-DMOSHI_BUILD_TOOLS=OFF`).

## Suggested next step (issue #131)

Do one trial on a Mac, which this read could not do: drop `-DGGML_CUDA=ON`, replace the `nvidia-smi`/`nvcc`/`sha256sum` checks with Mac equivalents, build, run `duplex-server`, and watch the "using device" line (expect a Metal device). Measure real-time factor and `free memory` output. If Metal falls short, `-DGGML_BACKEND_DL=ON -DGGML_CPU_ALL_VARIANTS=ON` with `-d CPU` is the documented CPU path, but the README's CPU benchmarks (best 4.24x/8.36x on a Ryzen AI MAX+ 395) suggest CPU is too slow for full duplex.
