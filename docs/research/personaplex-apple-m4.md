# PersonaPlex 7B on Apple M4 (base chip, 16 GB)

Research for [issue #21](https://github.com/Victor1890/dundie/issues/21). Read 2026-12-13. Nothing was installed, built or run, and no weights were downloaded.

Real time: 12.5 frames/s, 80 ms or less per frame.

Labels: **[V]** read in a primary source. **[R]** reported by a third party, not reproduced. **[I]** inference.

## Verdict

| Question | Answer |
|---|---|
| Can it run in real time on base M4, 16 GB? | Plausible with 4-bit MLX, not proven. No published measurement of `nvidia/personaplex-7b-v1` on a base M4. |
| Best runtime to test first | Python MLX (`moshi_mlx` model code) with encode, model and decode pipelined |
| 8-bit | Not published on base M4. Do not plan on it **[I]** |
| moshi.cpp on Metal | No blocker found in source. Speed not published |
| Licence | Fine for personal local use with NVIDIA-licensed weights. Avoid the CC-BY-NC conversions |

The test that closes the question: run a 4-bit MLX port on the owner's M4 for 5 minutes, record mean and p95 frame interval, and listen to the output.

## Measured numbers

Apple lists memory bandwidth as M4 120, M4 Pro 273, M4 Max up to 546 GB/s ([Apple](https://www.apple.com/newsroom/2024/10/apple-introduces-m4-pro-and-m4-max/)). Numbers from larger chips do not carry down to the base M4 **[I]**.

| Runtime | Chip | Weights | Per 80 ms frame | Source |
|---|---|---|---|---|
| personaplex-edge (MLX, 3-stage pipeline) | M4 MacBook Pro 16 GB | 4-bit, group 32 | output interval mean 66.6 ms, p95 83.1 ms, 7.7% late; peak MLX 5.03 GiB | **[R]** [card](https://huggingface.co/Mayank022/personaplex-edge-q4) |
| mu-hashmi/personaplex-mlx | M4 Max 48 GB | 4-bit | 72 ms | **[R]** [example3](https://github.com/icaoberg/nvidia-personaplex/blob/9a63880/examples/example3/README.md) |
| same | M4 Max 48 GB | 8-bit | 75 ms | same |
| speech-swift, full-duplex | M2 Max 64 GB | demo default | about 80-95 ms (over budget) | **[V]** [demo README](https://github.com/soniqo/speech-swift/blob/e2fbb6d/Examples/PersonaPlexDemo/README.md) |
| speech-swift | M2 Max | 8-bit / 4-bit | 112 / 158 ms | **[V]** [model doc](https://github.com/soniqo/speech-swift/blob/e2fbb6d/docs/models/personaplex.md) |
| conversion card, runtime not named | M4 Pro | 4-bit | about 26 ms | **[R]** [card](https://huggingface.co/msebastianb/personaplex-7b-mlx-4bit) |
| Acelogic/personaplex-mlx | "M1/M2/M3", not specified | 4-bit | about 65 ms | **[R]** [README](https://github.com/Acelogic/personaplex-mlx/blob/71a4445/README.md) |
| NVIDIA PyTorch, CPU / patched MPS | M4 Max | BF16 | 136 / 229 ms | **[R]** [example3](https://github.com/icaoberg/nvidia-personaplex/blob/9a63880/examples/example3/README.md) |
| moshi.cpp Metal | any | q4_k | not published | |
| audio.cpp Metal | base M4 | any | not published | |

Caveats on the only base-M4 row:

- The checkpoint is [`kyutai/personaplex-rl-seamless`](https://huggingface.co/kyutai/personaplex-rl-seamless), a CC-BY-NC fine-tune, not v1. Same architecture, so timing should carry over **[I]**.
- "M4 MacBook Pro 16 GB" means the base chip **[I]**.
- It sits oddly beside 72 ms on an M4 Max for another port. Pipelining the three stages may explain it **[I]**. Treat it as unconfirmed.
- A fanless MacBook Air may throttle below this **[I]**.

### Memory

| Build | Size | On 16 GB |
|---|---|---|
| speech-swift 8-bit | about 9.5 GB with KV cache; its doc asks for 24+ GB **[V]** | Too tight |
| speech-swift 4-bit | about 6.4 GB **[V]** | Fits |
| personaplex-edge 4-bit | 5.03 GiB peak **[R]** | Fits |
| audio.cpp Q4_K (upstream GGUF) | 11.17 GiB peak on M5 Max **[R]** ([source](https://huggingface.co/bkholyday/personaplex-7b-v1-q4_k-qkv32-mac)) | Too tight **[I]** |
| mu-hashmi, quantizing at load from the 16.7 GB BF16 file | load peak not published | Startup may swap **[I]** |

### 4-bit quality

Sources disagree, and each used a different conversion:

- speech-swift: its 4-bit output is garbled; use 8-bit ([model doc](https://github.com/soniqo/speech-swift/blob/e2fbb6d/docs/models/personaplex.md), [4-bit card](https://huggingface.co/aufklarer/PersonaPlex-7B-MLX-4bit)).
- personaplex-edge: keyword coverage 52.38% for both Q4 and BF16; output ASR word error 6.57% against 4.37%. 14 prompts, rl-seamless, no listening study ([card](https://huggingface.co/Mayank022/personaplex-edge-q4)).
- mu-hashmi: used at 4-bit by default in a live example; no quality measurement.

So "4-bit is unusable" is shown for one conversion only. Listen before deciding.

## moshi.cpp on Metal

Checked [moshi.cpp f1fabbd](https://github.com/Codes4Fun/moshi.cpp/tree/f1fabbd) with [ggml `for_moshi` 8cf09e9c](https://github.com/Codes4Fun/ggml/tree/8cf09e9c).

- **[V]** The fork's two changes are [ELU for Vulkan](https://github.com/Codes4Fun/ggml/commit/8cf09e9c) and a [larger CUDA argsort](https://github.com/Codes4Fun/ggml/commit/2f9a31a2). Neither is a new op.
- **[V]** Metal already supports ELU ([ggml-metal-device.m](https://github.com/Codes4Fun/ggml/blob/8cf09e9c/src/ggml-metal/ggml-metal-device.m), `ggml_metal_device_supports_op`), and also the other op kinds the graph uses: conv, transposed conv, mul_mat, soft_max, norm, rms_norm, set_rows with BF16 destination, argsort, top_k.
- **[V]** The device is picked with `ggml_backend_init_best()` ([common_ggml.h](https://github.com/Codes4Fun/moshi.cpp/blob/f1fabbd/tools/common_ggml.h)). No CUDA or Vulkan call is hard-coded. CMake has an `APPLE` rpath branch.
- **[V]** Each graph runs on one backend (`ggml_backend_graph_compute`), with no CPU fallback. An op Metal rejects for a given shape or type would abort.
- **[I]** It should build with upstream or forked ggml on macOS. Shape and contiguity limits can only be confirmed by running it.
- The README and releases cover Linux and Windows only **[V]**.
- One [issue comment](https://github.com/Codes4Fun/moshi.cpp/issues/1#issuecomment-6119429473) mentions an M1 Max but also says it was compiled with HIP, so it is not evidence of a Mac run.

## Runtimes behind our wire protocol

Protocol: local TCP, 1 byte type, 4 bytes length. `start` (voice, persona), `audio` (1920 float32 at 24 kHz), `end`; back `ready`, `audio`, `text`, `busy`, `error`. None speaks it; each needs a server or adapter.

| Runtime | Persona text | Voice presets | Full-duplex stream | Text out | Adapter work | Long calls |
|---|---|---|---|---|---|---|
| moshi.cpp + our C++ server | yes | yes | yes | yes | none beyond the Linux server **[I]** | our pin patch applies |
| [mu-hashmi/personaplex-mlx](https://github.com/mu-hashmi/personaplex-mlx/tree/7b29cfc) (Python) | yes | yes | yes | yes | small: replace the WebSocket/Opus layer | prompt lost; errors at 5024 frames by default |
| [personaplex-edge](https://huggingface.co/Mayank022/personaplex-edge-q4) (Python) | yes | yes | yes, float32 frames | yes | smallest; conversion must target v1 | prompt lost **[I]** |
| [speech-swift](https://github.com/soniqo/speech-swift/tree/e2fbb6d) (Swift) | yes | yes | yes, `respondRealtime` | **no**, yields audio only | Swift server plus a text patch | prompt lost; loop ends at 6000 frames |
| [audio.cpp](https://github.com/0xShug0/audio.cpp/tree/c94f608) (C++, Metal) | yes | yes | yes, [`/v1/audio/speech/live`](https://github.com/0xShug0/audio.cpp/blob/c94f608/app/server/api.md) HTTP chunked + SSE | yes | medium: protocol bridge | hard stop at context end |
| [kyutai moshi_mlx](https://github.com/kyutai-labs/moshi/tree/e6a55d2/moshi_mlx) | no PersonaPlex support found | no | Moshi only | | not usable as is | |
| [NVIDIA/personaplex](https://github.com/NVIDIA/personaplex/tree/5eaf657) | yes | yes | yes | yes | no MLX; too slow on Mac | pins the prompt |

## The context-wrap problem, per runtime

Our Linux patch keeps the voice and persona slots when the KV ring wraps. NVIDIA's own code now does this too ([Endless Conversations](https://github.com/NVIDIA/personaplex/blob/5eaf657/README.md), `PinnedRingKVCache`).

- **mu-hashmi: same problem [V code, I effect].** `make_rot_cache` builds `RotatingKVCache` with the default `keep=0` ([transformer.py:286](https://github.com/mu-hashmi/personaplex-mlx/blob/7b29cfc/personaplex_mlx/modules/transformer.py), [kv_cache.py:62](https://github.com/mu-hashmi/personaplex-mlx/blob/7b29cfc/personaplex_mlx/modules/kv_cache.py)). Also, `transformer.py:150` slices the front off the buffer once it exceeds `context` (3000, with a 4096 buffer), which drops the prompt even before the wrap. A fix needs both: set `keep` to the prompt length and stop that slice.
- **personaplex-edge: likely the same [I].** It loads `moshi_mlx==0.3.0` models and no `keep` is set in its code.
- **speech-swift: same outcome, different mechanism [V code, I effect].** The cache is `KVCacheSimple` ([TemporalTransformer.swift:225](https://github.com/soniqo/speech-swift/blob/e2fbb6d/Sources/PersonaPlex/TemporalTransformer.swift)), which grows without limit. The normal path attends to the last 3000 entries only (line 67), so the prompt drops after about 4 minutes. The compiled path (`forwardStep`, used after `warmUp()`) has no window, so the prompt stays but memory and step time grow. `respondRealtime` caps the loop at 6000 frames ([PersonaPlex.swift:1062](https://github.com/soniqo/speech-swift/blob/e2fbb6d/Sources/PersonaPlex/PersonaPlex.swift)).
- **audio.cpp: no gibberish, an error instead [V code].** The main step throws `PersonaPlex main step exceeded LM context` once the cache is full ([lm_runtime.cpp:371](https://github.com/0xShug0/audio.cpp/blob/c94f608/src/models/personaplex/lm_runtime.cpp)). About 4 minutes per session.

## Licences

### Weights

- `nvidia/personaplex-7b-v1` is under the [NVIDIA Open Model License](https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-open-model-license/) (last modified 2025-10-24), plus CC-BY-4.0 for the Moshi base ([model card](https://huggingface.co/nvidia/personaplex-7b-v1)) **[V]**.
- It allows commercial use and derivative models; NVIDIA claims no rights in outputs. Redistribution requires a copy of the agreement and the notice "Licensed by NVIDIA Corporation under the NVIDIA Open Model License". Use must follow NVIDIA's Trustworthy AI terms, and rights end if a safety guardrail is bypassed **[V]**.

| Conversion | Declares | Note |
|---|---|---|
| [aufklarer 4-bit](https://huggingface.co/aufklarer/PersonaPlex-7B-MLX-4bit), [8-bit](https://huggingface.co/aufklarer/PersonaPlex-7B-MLX-8bit) (speech-swift default) | CC-BY-NC-4.0 | **Conflict.** The 4-bit card says "same as upstream PersonaPlex"; upstream is not non-commercial. No NVIDIA licence copy or notice in the file list |
| [personaplex-edge-q4](https://huggingface.co/Mayank022/personaplex-edge-q4) | CC-BY-NC-4.0 and NVIDIA | NC is real here: it comes from the rl-seamless base |
| [msebastianb 4-bit](https://huggingface.co/msebastianb/personaplex-7b-mlx-4bit), [samttran 4-bit](https://huggingface.co/samttran/personaplex-7b-v1-mlx-q4) | NVIDIA | Matches upstream |
| Codes4Fun q4_k GGUF (our Linux build) | none, only `base_model` | Upstream terms still apply **[I]** |

The NVIDIA licence lets a converter add terms to its own modifications, so the NC label on aufklarer may bind its files despite the wrong explanation **[I]**. Avoid it: convert from v1, or use an NVIDIA-declared conversion. Third-party conversions have not been checked for correctness.

### Runtime code

| Code | Licence |
|---|---|
| moshi.cpp, ggml | MIT |
| mu-hashmi/personaplex-mlx | MIT |
| personaplex-edge code | MIT |
| moshi_mlx | MIT |
| speech-swift | Apache-2.0 |
| audio.cpp | Apache-2.0 |

None restricts our use.

## Side finding: possible moshi.cpp input bug (affects Linux too)

**[V code, not run].** In [lm.h at f1fabbd](https://github.com/Codes4Fun/moshi.cpp/blob/f1fabbd/src/moshi/models/lm.h), live PersonaPlex writes the user's 8 audio codes into slots 9-16 (line 819). The depformer then returns 16 codes and line 940 writes all of them into slots 1-16 of the next position, which overwrites user slots 10-16 (the ones with delay 1) before they are read. Only slot 9 survives. NVIDIA's reference fills only slots not provided by the user; speech-swift and audio.cpp do the same.

Reported in [moshi.cpp issue #1](https://github.com/Codes4Fun/moshi.cpp/issues/1#issuecomment-6119429473), where fixing it did not by itself restore comprehension. It may explain weak replies in our build. It needs its own ticket and an A/B test.
