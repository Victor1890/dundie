import asyncio
import os
from aiortc import RTCPeerConnection, RTCSessionDescription, MediaStreamTrack
from aiortc.contrib.media import MediaRecorder
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, APIRouter, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from faster_whisper import WhisperModel
import numpy as np
from scipy.signal import resample_poly

def lifespan(app: FastAPI):
    print("Loading Whisper model...")
    whisper_model = WhisperModel("medium", device="cpu", compute_type="int8")
    app.state.whisper_model = whisper_model
    print("Model loaded.")
    yield

app = FastAPI(
    title="Whisper WebRTC Transcription API",
    description="A FastAPI server that accepts WebRTC audio streams and transcribes them using the Whisper model.",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

router = APIRouter(prefix="/api")

@router.get("/")
async def root():
    return {"message": "Hello World"}


class ConnectionWSManager:
    def __init__(self):
        self.connections: dict[str, WebSocket] = {}
    
    async def connect(self, ws: WebSocket, session_id: str):
        await ws.accept()
        self.connections[session_id] = ws
    
    async def disconnect(self, session_id: str):
        if session_id in self.connections:
            del self.connections[session_id]

    async def send_to(self, session_id: str, payload):
        ws = self.connections.get(session_id)
        if not ws:
            return

        try:
            if isinstance(payload, str):
                await ws.send_text(payload)
            elif isinstance(payload, dict):
                await ws.send_json(payload)
            elif isinstance(payload, bytes):
                await ws.send_bytes(payload)
        except WebSocketDisconnect:
            await self.disconnect(session_id)
        except Exception as e:
            print(f"[WebSocket Send Error][{session_id}]: {e}")
            await self.disconnect(session_id)

class EventEmitter:
    DEFAULT_MAX_LISTENERS = 10

    def __init__(self):
        self._listeners: dict[str, list] = {}
        self._max_listeners = self.DEFAULT_MAX_LISTENERS

    def _check_limit(self, event_name: str):
        if len(self._listeners.get(event_name, [])) >= self._max_listeners:
            print(f"Warning: More than {self._max_listeners} listeners for '{event_name}'.")

    def on(self, event_name: str, listener):
        self._listeners.setdefault(event_name, [])
        self._check_limit(event_name)
        self._listeners[event_name].append(listener)

    def off(self, event_name: str, listener):
        if event_name in self._listeners:
            self._listeners[event_name].remove(listener)

    async def emit(self, event_name: str, *args, **kwargs):
        for listener in self._listeners.get(event_name, []):
            result = listener(*args, **kwargs)
            if asyncio.iscoroutine(result):
                await result

class AudioTrackAdapter(MediaStreamTrack):
    """
    Reason to change: WebRTC audio format or resampling strategy changes.
    Emits: "audio_chunk" with a float32 numpy array at 16kHz mono.
    """
    kind = "audio"

    def __init__(self, track: MediaStreamTrack, emitter: EventEmitter):
        super().__init__()
        self.track = track
        self._emitter = emitter

    async def recv(self):
        frame = await self.track.recv()
        raw = frame.to_ndarray()
        if raw.dtype == np.int16:
            audio = raw.astype(np.float32) / 32768.0
        else:
            audio = raw.astype(np.float32)  # already float, don't divide
        if audio.ndim > 1:
            audio = np.mean(audio, axis=0)
        # audio_16k = audio[::3]  # 48kHz → 16kHz
        audio_16k = resample_poly(audio, up=1, down=3).astype(np.float32)
        audio_16k = np.clip(audio_16k, -1.0, 1.0)
        await self._emitter.emit("audio_chunk", audio_16k)
        return frame

class TranscriptionService:
    def __init__(
        self,
        model: WhisperModel,
        emitter: EventEmitter,
        session_id: str,
        sample_rate: int = 16000,
        buffer_seconds: int = 3
    ):
        self._model = model
        self._emitter = emitter
        self._session_id = session_id
        self._buffer: list[np.ndarray] = []
        self._threshold = sample_rate * buffer_seconds

        emitter.on("audio_chunk", self._on_audio_chunk)

    def _on_audio_chunk(self, audio: np.ndarray):
        self._buffer.append(audio)
        if sum(len(b) for b in self._buffer) >= self._threshold:
            audio_data = np.concatenate(self._buffer, dtype=np.float32)
            self._buffer.clear()
            asyncio.create_task(self._transcribe(audio_data))

    async def _transcribe(self, audio_data: np.ndarray):
        try:
            segments, _ = self._model.transcribe(
                audio_data,
                language="en",                      # avoid per-chunk language detection
                vad_filter=True,
                vad_parameters={
                    "threshold": 0.5,
                    "min_speech_duration_ms": 100,  # catch short utterances
                    "min_silence_duration_ms": 100, # suited for short clips
                    "speech_pad_ms": 80,            # minimal padding for 3s chunks
                },
                condition_on_previous_text=False,   # independent chunks, no prior context
                no_speech_threshold=0.6,
                beam_size=5,
            )
            for segment in segments:
                text = segment.text.strip()
                if text:
                    await self._emitter.emit("transcription", self._session_id, text)
        except Exception as e:
            await self._emitter.emit("transcription_error", self._session_id, str(e))

emitter = EventEmitter()
manager = ConnectionWSManager()

@router.post("/offer")
async def offer(req: Request):
    
    payload_data = await req.json()
    if "sdp" not in payload_data or "type" not in payload_data:
        raise HTTPException(status_code=400, detail="Invalid payload format: 'sdp' and 'type' fields are required.")

    session_id = payload_data.get("session_id")
    if not session_id:
        raise HTTPException(
            status_code=400,
            detail="Invalid payload format: 'session_id' is required."
        )
    
    
    TranscriptionService(req.app.state.whisper_model, emitter, session_id=session_id)

    async def on_transcription(target_session_id: str, text: str):
        print(f"[Transcription][{target_session_id}]: {text}")
        await manager.send_to(target_session_id, text)

    async def on_transcription_error(target_session_id: str, err: str):
        await manager.send_to(target_session_id, {"session_id": target_session_id, "error": err})

    # Output behavior lives here — not inside AudioTrackAdapter or TranscriptionService
    emitter.on("transcription", on_transcription)
    emitter.on("transcription_error", on_transcription_error)
    
    pc = RTCPeerConnection()
    storage_dir = os.path.join(os.getcwd(), "storage")
    os.makedirs(storage_dir, exist_ok=True)
    recorder = MediaRecorder(os.path.join(storage_dir, f"{session_id}.wav"))
    
    @pc.on("connectionstatechange")
    async def on_connectionstatechange():
        print(f"[WebRTC][{session_id}] State: {pc.connectionState}")
        if pc.connectionState in ["failed", "closed"]:
            await cleanup_session(pc, recorder)

    @pc.on("track")
    def on_track(track):
        if track.kind == "audio":
            recorder.addTrack(AudioTrackAdapter(track, emitter))

        @track.on("ended")
        async def on_ended():
            await recorder.stop()
            
    offer = RTCSessionDescription(sdp=payload_data["sdp"], type=payload_data["type"])
    await pc.setRemoteDescription(offer)
    await recorder.start()

    answer = await pc.createAnswer()
    await pc.setLocalDescription(answer)

    return {
        "session_id": session_id,
        "sdp": pc.localDescription.sdp,
        "type": pc.localDescription.type
    }


async def cleanup_session(pc: RTCPeerConnection, recorder: MediaRecorder):
    """Gracefully closes encoders and writes final chunk headers to disk"""
    try:
        if recorder:
            await recorder.stop()
    except Exception:
        pass
    try:
        await pc.close()
    except Exception:
        pass
    print("[WebRTC] Session cleaned up completely")

@app.websocket("/ws/transcriptions/{session_id}")
async def websocket_transcriptions(ws: WebSocket, session_id: str):
    await manager.connect(ws, session_id)
    try:
        while True:
            await ws.receive_text()  # Keep connection alive; no client messages expected
    except WebSocketDisconnect:
        await manager.disconnect(session_id)
    except Exception as e:
        print(f"[WebSocket Error]: {e}")
        await manager.disconnect(session_id)

app.include_router(router)
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=4000)
