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

- [ ] **Implement live interruption detection**: Inside your inbound audio loop, check if `session_state["is_generating"] == True` and `rms >= RMS_THRESHOLD`. If both are true, trigger `session_state["interrupt_flag"].set()`.
- [ ] **Build an output queue flushing routine**: When the interruption flag is set, immediately purge all pending audio packets from the `output_queue` so outdated audio stops being processed.
- [ ] **Create a Client Eviction Signal**: Design a JSON control packet to send over the WebSocket (e.g., `await ws.send_json({"type": "interrupt_clear"})`) that instructs the frontend to instantly dump its local hardware audio playback buffers.
- [ ] **Implement Context Truncation**: Write a function to prune the model's history buffer, rolling back and deleting any tokens the AI generated after the exact timestamp the user broke in.

---

## 🟧 Phase 3: Network-to-Model Real-Time Alignment
*Your script relies on arbitrary network chunks. Sesame expects uniform, continuous inputs matched to its model clock.*

- [ ] **Change the sample rate**: Update `SAMPLE_RATE = 16000` to `24000` (24 kHz) to natively match Sesame's high-fidelity audio pipeline.
- [ ] **Build an 80ms Frame Bundler**: Sesame’s Mimi tokenizer requires a strict **12.5 Hz cadence** (updates exactly every 80ms). Create a sliding window buffer that aggregates your arbitrary WebSocket binary chunks and yields chunks of exactly `24000 * 0.080 = 1920` samples.
- [ ] **Deprecate batch processing**: Remove `Faster-Whisper` and `model.transcribe()`. Replace it with a model architecture that accepts streaming features packet-by-packet without waiting for a full phrase to end.

---

## 🟥 Phase 4: Tokenization & Multi-Codebook Math (Mimi Integration)
*Your script treats audio as flat 1D arrays of floats. You must swap text characters for multi-dimensional neural vectors.*

- [ ] **Integrate Mimi (Neural Audio Codec Model)**: Replace your text pipeline with the open-source Mimi neural audio tokenizer to compress incoming 80ms raw frames directly into multi-dimensional discrete codebook matrices.
- [ ] **Implement Multi-Codebook assembly logic**: Update your data handlers to process Mimi’s split RVQ structure, managing shape `[Sequence Length, Number of Codebooks]` rather than single-dimensional raw PCM bytes.
- [ ] **Set up an Autoregressive Model Loop**: Implement the generator loop where the core transformer predicts the semantic base token ("zeroth codebook"), and passes it to the acoustic depth decoder to complete the sound properties.

---

## 🟦 Phase 5: Prompt Injection & Client Synchronization
*Your script can only respond to what the user says. A true assistant must weave system knowledge and smooth networking together.*

- [ ] **Implement Interleaved Prompt Injection**: Build an ingestion manager that allows the server to inject raw text strings (like API updates, tools, or memory prompts) and convert them into tokens that mix seamlessly with the user's audio token stream.
- [ ] **Deploy a Client-Side Jitter Buffer**: Build or implement a client-side audio consumer queue in the frontend browser to smoothly stitch together incoming 24 kHz WebSocket raw packets, removing popping and robotic clicks caused by network jitter.
