import asyncio
import os
import uuid
from aiortc import RTCPeerConnection, RTCSessionDescription, MediaStreamTrack
from aiortc.contrib.media import MediaRecorder
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, APIRouter, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from faster_whisper import WhisperModel
import numpy as np

def lifespan(_app: FastAPI):
    print("Loading Whisper model...")
    global whisper_model
    whisper_model = WhisperModel("tiny", device="cpu", compute_type="int8")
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
        self.connections: list[WebSocket] = []
    
    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.connections.append(ws)
    
    async def disconnect(self, ws: WebSocket):
        self.connections.remove(ws)
    
    async def broadcast(self, payload):
        for connection in self.connections:
            try:
                if isinstance(payload, str):
                    await connection.send_text(payload)
                elif isinstance(payload, dict):
                    await connection.send_json(payload)
                elif isinstance(payload, bytes):
                    await connection.send_bytes(payload)
                
            except WebSocketDisconnect:
                await self.disconnect(connection)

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
        audio = frame.to_ndarray().astype(np.float32) / 32768.0
        if audio.ndim > 1:
            audio = np.mean(audio, axis=0)
        audio_16k = audio[::3]  # 48kHz → 16kHz
        await self._emitter.emit("audio_chunk", audio_16k)
        return frame

class TranscriptionService:
    def __init__(self, model: WhisperModel, emitter: EventEmitter, sample_rate: int = 16000, buffer_seconds: int = 3):
        self._model = model
        self._emitter = emitter
        self._buffer: list[np.ndarray] = []
        self._threshold = sample_rate * buffer_seconds

        emitter.on("audio_chunk", self._on_audio_chunk)

    def _on_audio_chunk(self, audio: np.ndarray):
        self._buffer.extend(audio)
        if len(self._buffer) >= self._threshold:
            audio_data = np.array(self._buffer, dtype=np.float32)
            self._buffer.clear()
            asyncio.create_task(self._transcribe(audio_data))

    async def _transcribe(self, audio_data: np.ndarray):
        try:
            segments, _ = self._model.transcribe(audio_data, beam_size=5)
            for segment in segments:
                text = segment.text.strip()
                if text:
                    await self._emitter.emit("transcription", text)
        except Exception as e:
            await self._emitter.emit("transcription_error", str(e))

emitter = EventEmitter()
TranscriptionService(whisper_model, emitter)
manager = ConnectionWSManager()

@router.post("/offer")
async def offer(payload: dict):
    
    if "sdp" not in payload or "type" not in payload:
        raise HTTPException(status_code=400, detail="Invalid payload format: 'sdp' and 'type' fields are required.")
    
    
    # Output behavior lives here — not inside AudioTrackAdapter or TranscriptionService
    emitter.on("transcription", lambda text: asyncio.create_task(manager.broadcast({"text": text})))
    emitter.on("transcription_error", lambda err: print(f"[Error]: {err}"))
    
    pc = RTCPeerConnection()
    storage_dir = os.path.join(os.getcwd(), "storage")
    os.makedirs(storage_dir, exist_ok=True)
    recorder = MediaRecorder(os.path.join(storage_dir, f"{uuid.uuid4()}.wav"))
    
    @pc.on("connectionstatechange")
    async def on_connectionstatechange():
        print(f"[WebRTC] State: {pc.connectionState}")
        if pc.connectionState in ["failed", "closed"]:
            await cleanup_session(pc, recorder)

    @pc.on("track")
    def on_track(track):
        if track.kind == "audio":
            recorder.addTrack(AudioTrackAdapter(track, emitter))

        @track.on("ended")
        async def on_ended():
            await recorder.stop()
            
    offer = RTCSessionDescription(sdp=payload["sdp"], type=payload["type"])
    await pc.setRemoteDescription(offer)
    await recorder.start()

    answer = await pc.createAnswer()
    await pc.setLocalDescription(answer)

    return {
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

@router.websocket("/ws/transcriptions")
async def websocket_transcriptions(ws: WebSocket):
    await manager.connect(ws)
    try:
        while True:
            await ws.receive_text()  # Keep connection alive; no client messages expected
    except WebSocketDisconnect:
        await manager.disconnect(ws)

app.include_router(router)
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=4000)
