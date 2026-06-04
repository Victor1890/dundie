# Checklist: Transitioning Cascaded Speech API to Real-Time Multimodal Architecture

This checklist maps out the technical modifications required to transform a traditional, sequential Python audio script (VAD → Batch STT → Text Response) into a low-latency, bidirectional conversational voice engine inspired by Sesame's architecture.

---

## 🟩 Phase 1: High-Concurrency & Full-Duplex Re-architecture
*Your current script blocks incoming traffic while processing `transcribe_phrase`. You must rewrite the WebSocket handler to support non-blocking, simultaneous reading and writing.*

- [x] **Split the WebSocket handler**: Replace the single `while True` loop inside `websocket_transcriptions` with three concurrent tasks managed by `asyncio.gather()` or `asyncio.TaskGroup()`:
  - `inbound_handler`: Continuously reads data from the socket.
  - `model_loop`: Processes data and generates responses.
  - `outbound_handler`: Continuously pushes audio back to the client.
- [x] **Implement thread-safe async queues**: 
  - Create an `input_queue = asyncio.Queue()` to feed your model engine.
  - Create an `output_queue = asyncio.Queue()` to hold outbound audio chunks.
- [x] **Add a centralized state manager**: Build a shared session dictionary to track the state of the conversation globally across loops:
  ```python
  session_state = {
      "is_generating": False,      # True when the model is actively streaming audio out
      "interrupt_flag": asyncio.Event(),
      "active": True
  }
  ```

---

## 🟨 Phase 2: Interruption Handling & State Flushes (The Barge-In Layer)
*Your current script cannot stop once a transcription starts. You need to instantly clear memory and stop playing audio when the user cuts off the AI.*

- [x] **Implement live interruption detection**: Inside your inbound audio loop, check if `session_state["is_generating"] == True` and `rms >= RMS_THRESHOLD`. If both are true, trigger `session_state["interrupt_flag"].set()`.
- [x] **Build an output queue flushing routine**: When the interruption flag is set, immediately purge all pending audio packets from the `output_queue` so outdated audio stops being processed.
- [x] **Create a Client Eviction Signal**: Design a JSON control packet to send over the WebSocket (e.g., `await ws.send_json({"type": "interrupt_clear"})`) that instructs the frontend to instantly dump its local hardware audio playback buffers.
- [x] **Implement Context Truncation**: Write a function to prune the model's history buffer, rolling back and deleting any tokens the AI generated after the exact timestamp the user broke in.

---

## 🟧 Phase 3: Hardware to 12.5 Hz Model Clock Synchronization
*Goal: Realign volatile network packets into uniform chronological windows native to Mimi's neural heartbeat.*

- [x] **Configure 24 kHz Monophonic Audio Stream**: Standardize client-side Web-Audio API recording to output uncompressed, single-channel 16-bit signed PCM audio at a strict **24,000 Hz sample rate**.
- [x] **Build a Sliding-Window Frame Aggregator**: Write a sliding array-buffer layer that collects arbitrary incoming network packet sizes and cleanly chunks them into strict 80-millisecond windows (`24000 samples/sec * 0.080 sec = 1920 samples`).
- [x] **Initialize the Stateful Codec Layer**: Install the necessary open-source PyTorch libraries and load the Kyutai Mimi model weight architecture:
  ```python
  from moshi.models import loaders
  from huggingface_hub import hf_hub_download
  mimi_weight = hf_hub_download(loaders.DEFAULT_REPO, loaders.MIMI_NAME)
  mimi_codec = loaders.get_mimi(mimi_weight, device="cpu")
  mimi_codec.set_num_codebooks(32)
  ```

---

## 🟥 Phase 4: Token Ingestion & Conversational Codebook Inference
*Goal: Transition away from text string reading. Feed discrete acoustic matrices into the neural model's brain.*

- [ ] **Implement Mimi Codebook Compression**: Pass the synchronous 1920-sample audio vectors through `mimi_codec.encode()`, translating raw continuous audio into discrete Multi-Layer Residual Vector Quantization (RVQ) token tensors.
- [ ] **Integrate the Audio-Language Model (CSM) Backbone**: Download and load an autoregressive model pretrained on Mimi audio tokens (such as `SesameAILabs/csm` or Kyutai's Moshi core).
- [ ] **Map Inbound Tokens to Transformer Context**: Feed the primary semantic layers (the "zeroth codebook tokens") directly into the transformer's multi-head attention cache, allowing the model to interpret speech features directly without any Intermediate Text Translation.
- [ ] **Run Parallel Background Text Logging**: Fork the internal attention layer outputs to a background task that asynchronously translates tokens to text strings strictly for rendering UI text logs, keeping it off the critical latency path.

---

## 🟦 Phase 5: Generative Token Synthesis & Waveform Reconstruction
*Goal: Reconstruct predicted token indices back into full-fidelity continuous audio waves on a rolling loop.*

- [ ] **Execute Autoregressive Token Generation**: Run inference on the CSM Backbone to predict the next sequential block of response tokens based on the conversational memory context.
- [ ] **Assemble Multi-Dimensional RVQ Tensors**: Package the primary generated semantic tokens and secondary acoustic depth tokens back into the expected matrix shape: `[Batch, Sequence, Codebooks]`.
- [ ] **Implement Mimi Waveform Reconstruction**: Pass the generated token matrix directly into `mimi_codec.decode()` to synthesize continuous, high-fidelity 24 kHz float waveforms.
- [ ] **Normalize and Stream Hardware Audio Bytes**: Cast the output float values back into standard uncompressed 16-bit integer bytes (`np.int16`) and push them into the `output_queue` for immediate streaming over the WebSocket.
- [ ] **Deploy Client Jitter Stamping**: Implement a micro-consumer audio queue on the frontend client (JavaScript AudioWorklet) to seamlessly link incoming raw 80ms binary bursts, preventing audible clicks or line drift.