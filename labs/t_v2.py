import asyncio
from concurrent.futures import ThreadPoolExecutor
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, APIRouter
from fastapi.middleware.cors import CORSMiddleware
from faster_whisper import WhisperModel
import numpy as np
from silero_vad import load_silero_vad, get_speech_timestamps
import os
from pathlib import Path
from datetime import datetime
import wave

os.environ["HF_TOKEN"] = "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"

executor = ThreadPoolExecutor(max_workers=4)
whisper_model: WhisperModel | None = None
silero_model = None

# ──────────────────────────────────────────────────────────────
# Silero VAD — ONNX, stateless per-chunk usage
# Model inputs:  input [batch, samples], state [2, batch, 128], sr []
# Model outputs: output [batch, 1], stateN [2, batch, 128]
#
# Strategy: for each independent 2-second chunk, reset state and
# run Silero frame-by-frame (512 samples = 32ms at 16kHz).
# Reject chunks where <40% of frames are classified as speech.
# ──────────────────────────────────────────────────────────────
SILERO_FRAME_SAMPLES = 512  # 32ms at 16kHz
SILERO_SR = np.array(16000, dtype=np.int64)
SILERO_THRESHOLD = 0.5           # per-frame speech prob threshold
SILERO_MIN_SPEECH_RATIO = 0.40  # fraction of frames that must be speech


def silero_is_speech(audio_np: np.ndarray) -> tuple[bool, float]:
    """
    Run Silero VAD on audio_np (float32, 16kHz, mono) using silero-vad package.
    Returns (is_speech, mean_speech_prob).
    """
    assert silero_model is not None, "Silero VAD model not initialized!"
    # get_speech_timestamps returns a list of speech segments (dicts with 'start' and 'end')
    speech_timestamps = get_speech_timestamps(audio_np, silero_model, return_seconds=False)
    is_speech = len(speech_timestamps) > 0
    # For mean_prob, we can approximate as the fraction of audio covered by speech
    speech_samples = sum([seg['end'] - seg['start'] for seg in speech_timestamps])
    mean_prob = speech_samples / len(audio_np) if len(audio_np) > 0 else 0.0
    print(f"silero_vad speech_segments={len(speech_timestamps)}, mean_prob={mean_prob:.3f}")
    return is_speech, mean_prob


def lifespan(_app: FastAPI):

    global whisper_model, silero_model

    print("Loading Silero VAD (silero-vad package) …")
    silero_model = load_silero_vad()
    print("Silero VAD ready.")

    print("Loading Whisper model (base.en) …")
    whisper_model = WhisperModel("base.en", device="cpu", compute_type="int8")
    print("Whisper model ready.")
    yield
    executor.shutdown(wait=True)


app = FastAPI(title="Whisper WebSocket Transcription API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
router = APIRouter(prefix="/api")


class ConnectionWSManager:
    def __init__(self):
        self.connections: dict[str, WebSocket] = {}

    async def connect(self, ws: WebSocket, session_id: str):
        await ws.accept()
        self.connections[session_id] = ws

    async def disconnect(self, session_id: str):
        self.connections.pop(session_id, None)

    async def send_to(self, session_id: str, payload: str):
        ws = self.connections.get(session_id)
        if ws:
            try:
                await ws.send_text(payload)
            except Exception:
                await self.disconnect(session_id)


manager = ConnectionWSManager()


async def process_audio_chunk(session_id: str, audio_bytes: bytes):
    if not audio_bytes:
        print(f"[{session_id}] No audio data received.")
        return

    # Debug: print first 20 int16 values from audio_bytes
    audio_int16 = np.frombuffer(audio_bytes, dtype=np.int16)
    print(f"[{session_id}] audio_bytes[:20] int16: {audio_int16[:20]}")

    # Convert PCM16 → float32 in [-1, 1]
    audio_np = audio_int16.astype(np.float32) / 32768.0
    print(f"[{session_id}] audio_np[:20] float32: {audio_np[:20]}")
    print(f"[{session_id}] audio_np shape: {audio_np.shape}, dtype: {audio_np.dtype}")

    # ── Stage 1: cheap RMS gate (drop dead silence) ──────────
    rms = float(np.sqrt(np.mean(audio_np ** 2)))
    print(f"[{session_id}] RMS: {rms:.6f}")
    if rms < 0.002:
        print(f"[{session_id}] Below silence threshold, skipping chunk.")
        return  # pure silence, nothing to transcribe

    # ── Stage 2: Silero VAD (neural speech/noise classifier) ──
    loop = asyncio.get_event_loop()
    is_speech, mean_prob = await loop.run_in_executor(
        executor, silero_is_speech, audio_np
    )
    print(f"[{session_id}] VAD result: is_speech={is_speech}, mean_prob={mean_prob:.3f}")
    if not is_speech:
        print(f"[{session_id}] Silero VAD rejected (mean_prob={mean_prob:.3f})")
        return

    print(f"[{session_id}] Silero VAD accepted (mean_prob={mean_prob:.3f}), sending to Whisper …")

    # ── Stage 3: Whisper inference ────────────────────────────
    def run_whisper():
        # vad_filter=True runs Silero again inside faster-whisper as a
        # second pass — belt-and-suspenders approach.
        segments, _info = whisper_model.transcribe(
            audio_np,
            beam_size=5,
            vad_filter=True,
            vad_parameters={
                "threshold": 0.5,
                "min_speech_duration_ms": 300,
                "min_silence_duration_ms": 300,
            },
            condition_on_previous_text=False,
            temperature=0.0,
            no_speech_threshold=0.5,
            language="en",
            compression_ratio_threshold=1.8,
            repetition_penalty=1.2,
        )

        valid_texts = []
        for seg in segments:
            print(
                f"[Transcript segment] no_speech_prob={seg.no_speech_prob:.3f}"
                f"  -> {seg.text!r}"
            )
            # Final safety net: Whisper's own no-speech confidence
            if seg.no_speech_prob <= 0.4:
                valid_texts.append(seg.text.strip())

        return " ".join(valid_texts).strip()

    transcript = await loop.run_in_executor(executor, run_whisper)
    if transcript:
        print(f"[{session_id}] ✓ {transcript}")
        await manager.send_to(session_id, transcript)


@app.websocket("/ws/transcriptions/{session_id}")
async def websocket_transcriptions(ws: WebSocket, session_id: str):
    await manager.connect(ws, session_id)

    SAMPLE_RATE = 16000
    BYTES_PER_SAMPLE = 2
    CHUNK_SECONDS = 2
    CHUNK_BYTES = SAMPLE_RATE * BYTES_PER_SAMPLE * CHUNK_SECONDS

    audio_buffer = bytearray()

    try:
        while True:
            message = await ws.receive()

            if "bytes" in message:
                data = message["bytes"]
            elif "text" in message:
                continue  # ignore stray text frames
            else:
                continue

            audio_buffer.extend(data)
            
            # Save raw audio for debugging
            debug_dir = Path("debug_audio")
            debug_dir.mkdir(exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            debug_file = debug_dir / f"{session_id}_{timestamp}.wav"
            
            with wave.open(str(debug_file), "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(BYTES_PER_SAMPLE)
                wf.setframerate(SAMPLE_RATE)
                wf.writeframes(audio_buffer)
            
            while len(audio_buffer) >= CHUNK_BYTES:
                chunk = bytes(audio_buffer[:CHUNK_BYTES])
                audio_buffer = audio_buffer[CHUNK_BYTES:]
                asyncio.create_task(process_audio_chunk(session_id, chunk))

    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"[{session_id}] WebSocket Error: {e}")
    finally:
        await manager.disconnect(session_id)


app.include_router(router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=4000)