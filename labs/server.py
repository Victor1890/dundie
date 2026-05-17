import asyncio
import os
import uuid
from aiortc import RTCPeerConnection, RTCSessionDescription, MediaStreamTrack
from aiortc.contrib.media import MediaRecorder
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, APIRouter, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from faster_whisper import WhisperModel
import numpy as np

def lifespan(app: FastAPI):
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


class AudioTranscriptionTrack(MediaStreamTrack):
    kind = "audio"

    def __init__(self, track):
        super().__init__()
        self.track = track
        self.audio_buffer = []  # Stores chunks of float32 audio
        self.sample_rate = 16000  # Whisper expects 16kHz
        # 16000 samples/sec * 3 seconds = 48000 samples
        self.chunk_threshold = self.sample_rate * 3 

    async def recv(self):
        # 1. Get the next audio frame from the WebRTC stream
        frame = await self.track.recv()
        
        # 2. Convert raw frame data to a numpy array
        # WebRTC audio is usually 48kHz. Convert to float32 format.
        audio_array = frame.to_ndarray().astype(np.float32) / 32768.0
        
        # If stereo, average the channels to make it mono
        if len(audio_array.shape) > 1:
            audio_array = np.mean(audio_array, axis=0)

        # 3. Downsample from 48kHz (standard WebRTC) to 16kHz (Whisper standard)
        # Simple downsampling by slicing every 3rd sample (48000 / 3 = 16000)
        audio_16k = audio_array[::3]
        self.audio_buffer.extend(audio_16k)

        # 4. Process buffer if we have accumulated enough audio (e.g., 3 seconds)
        if len(self.audio_buffer) >= self.chunk_threshold:
            # Convert list to a flat numpy array for Whisper
            audio_data = np.array(self.audio_buffer, dtype=np.float32)
            self.audio_buffer.clear()  # Clear buffer for next window

            # Run transcription asynchronously in a separate thread to prevent blocking WebRTC
            asyncio.create_task(self.transcribe_audio(audio_data))

        return frame

    async def transcribe_audio(self, audio_data):
        try:
            # Run inference
            segments, _ = whisper_model.transcribe(audio_data, beam_size=5)
            
            # Print text results to the console as they complete
            for segment in segments:
                if segment.text.strip():
                    print(f"[Transcription]: {segment.text}")
        except Exception as e:
            print(f"Transcription error: {e}")

@router.post("/offer")
async def offer(payload: dict):
    
    if "sdp" not in payload or "type" not in payload:
        raise HTTPException(status_code=400, detail="Invalid payload format: 'sdp' and 'type' fields are required.")
    
    pc = RTCPeerConnection()
    cwd = os.getcwd()
    storage_dir = f"{cwd}/storage"
    os.makedirs(storage_dir, exist_ok=True)  # Ensure storage directory exists
    file_path = f"{storage_dir}/{uuid.uuid4()}.wav"
    recorder = MediaRecorder(file_path)
    
    # 3. Setup Connection Lifecycle Hooks
    @pc.on("connectionstatechange")
    async def on_connectionstatechange():
        print(f"[WebRTC] Connection state is {pc.connectionState}")
        if pc.connectionState in ["failed", "closed"]:
            await cleanup_session(pc, recorder)

    @pc.on("track")
    def on_track(track):
        print(f"[WebRTC] Track {track.kind} received from client")
        if track.kind == "audio":
            print("Audio track received! Starting transcriber...")
            # transcriber_track = AudioTranscriptionTrack(track)
            recorder.addTrack(track)   # Records client's voice

        @track.on("ended")
        async def on_ended():
            print(f"[WebRTC] Track {track.kind} ended")
            await recorder.stop()
            
    # 4. Handle incoming Offer and kick off recording
    offer = RTCSessionDescription(sdp=payload["sdp"], type=payload["type"])
    await pc.setRemoteDescription(offer)
    await recorder.start()

    # 5. Create Answer and Apply Locally
    answer = await pc.createAnswer()
    await pc.setLocalDescription(answer)

    # 6. Return standard WebRTC SDP JSON back to the client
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


@app.websocket("/ws/webrtc-signaling")
async def webhooks(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_json()
            msg_type = data.get("type")
            session_id = data.get("sessionId")

            if msg_type == "control" and data.get("action") == "stop":
                break

            if msg_type != "webrtc.offer":
                continue

            pc = RTCPeerConnection()

            # Define file path
            # pwd equivalent to python's os.getcwd() which is the root of the project where main.py is located
            cwd = os.getcwd()
            storage_dir = f"{cwd}/storage"
            os.makedirs(storage_dir, exist_ok=True)  # Ensure storage directory exists
            file_path = f"{storage_dir}/{session_id}.wav"
            recorder = MediaRecorder(file_path)

            @pc.on("track")
            def on_track(track):
                if track.kind == "audio":
                    # recorder.addTrack(track)
                    # asyncio.create_task(recorder.start())
                    print("Audio track received! Starting transcriber...")
                    transcriber_track = AudioTranscriptionTrack(track)
                    pc.addTrack(transcriber_track)
                    asyncio.create_task(recorder.start())
            
                @track.on("ended")
                async def on_ended(track):
                    print(f"Track {track.kind} ended")
                    await recorder.stop()

            offer = RTCSessionDescription(sdp=data["sdp"], type="offer")
            await pc.setRemoteDescription(offer)
            
            answer = await pc.createAnswer()
            await pc.setLocalDescription(answer)

            await websocket.send_json(
                {
                    "type": "webrtc.answer",
                    "sdp": pc.localDescription.sdp,
                    "sessionId": session_id,
                }
            )
            await websocket.send_json(data)
    except WebSocketDisconnect:
        print(
            f"[Signaling] Client disconnected via WebSocket closure for session {session_id}"
        )
    except Exception:
        pass
        # print(e)

app.include_router(router)
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=4000)
