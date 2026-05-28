import asyncio
from concurrent.futures import ThreadPoolExecutor
from aiortc import RTCPeerConnection, RTCSessionDescription, MediaStreamTrack
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, APIRouter, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from faster_whisper import WhisperModel
import numpy as np
from scipy.signal import resample_poly
import av

executor = ThreadPoolExecutor(max_workers=4)

def lifespan(_app: FastAPI):
    print("Loading Whisper model...")
    global whisper_model
    whisper_model = WhisperModel("large-v3", device="cpu", compute_type="int8")
    yield
    executor.shutdown(wait=True)

app = FastAPI(title="Whisper WebRTC Transcription API", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
router = APIRouter(prefix="/api")

class ConnectionWSManager:
    def __init__(self):
        self.connections: dict[str, WebSocket] = {}
    async def connect(self, ws: WebSocket, session_id: str):
        await ws.accept()
        self.connections[session_id] = ws
    async def disconnect(self, session_id: str):
        if session_id in self.connections:
            del self.connections[session_id]
    async def send_to(self, session_id: str, payload: str):
        ws = self.connections.get(session_id)
        if ws:
            try:
                await ws.send_text(payload)
            except:
                await self.disconnect(session_id)

manager = ConnectionWSManager()

@router.post("/offer")
async def offer(req: Request):
    payload_data = await req.json()
    session_id = payload_data.get("session_id")
    
    if not session_id or "sdp" not in payload_data or "type" not in payload_data:
        raise HTTPException(status_code=400, detail="Invalid payload")

    pc = RTCPeerConnection()
    
    @pc.on("connectionstatechange")
    async def on_connectionstatechange():
        print(f"[WebRTC][{session_id}] State: {pc.connectionState}")
        if pc.connectionState in ["failed", "closed"]:
            try:
                await pc.close()
            except: pass

    @pc.on("track")
    def on_track(track: MediaStreamTrack):
        if track.kind == "audio":
            asyncio.create_task(process_audio_memory(track))

    async def process_audio_memory(track: MediaStreamTrack, debug=False):
        SAMPLE_RATE = 16000
        CHUNK_SECONDS = 5  # Keep this at 5 seconds minimum
        CHUNK_SAMPLES = SAMPLE_RATE * CHUNK_SECONDS
        buffer: list[np.ndarray] = []

        # Use FFmpeg to perfectly convert ANY incoming audio to Mono, 16kHz, Float32
        resampler = av.AudioResampler(format='flt', layout='mono', rate=SAMPLE_RATE)

        async def flush(chunks: list[np.ndarray]):
            if not chunks:
                return
            
            audio_np = np.concatenate(chunks)
            if len(audio_np) < SAMPLE_RATE // 2: 
                return
                
            loop = asyncio.get_event_loop()
            
            def run_whisper():
                segments, info = whisper_model.transcribe(
                    audio_np,
                    beam_size=5,
                    vad_filter=True,
                    vad_parameters={"threshold": 0.6, "min_speech_duration_ms": 250},
                    condition_on_previous_text=False, 
                    temperature=0.0,
                    no_speech_threshold=0.5,
                    
                    # --- NEW FIXES FOR TOKEN LOOPING ---
                    language="es",                  # 1. STOP auto-detecting language on noise (Change to "en" if needed)
                    compression_ratio_threshold=1.8, # 2. Automatically delete highly repetitive stuttering
                    repetition_penalty=1.2           # 3. Punish the AI for repeating the same word
                )
                
                valid_texts = []
                
                for seg in segments:
                    if seg.no_speech_prob <= 0.6:
                        valid_texts.append(seg.text)
                
                return " ".join(valid_texts).strip()
            
            transcript = await loop.run_in_executor(executor, run_whisper)
            if transcript:
                print(f"[{session_id}] {transcript}")
                await manager.send_to(session_id, transcript)

        try:
            while True:
                frame = await track.recv()
                
                # Let PyAV do the heavy lifting of resampling and converting to mono/float
                for r_frame in resampler.resample(frame):
                    # For 'flt' mono, to_ndarray() returns shape (1, samples)
                    audio = r_frame.to_ndarray()[0] 
                    buffer.append(audio)

                total_samples = sum(len(c) for c in buffer)
                if total_samples >= CHUNK_SAMPLES:
                    chunk = buffer.copy()
                    buffer.clear()
                    asyncio.create_task(flush(chunk))

        except Exception as e:
            print(f"[{session_id}] Track ended: {e}")
            await flush(buffer)

    offer_sdp = RTCSessionDescription(sdp=payload_data["sdp"], type=payload_data["type"])
    await pc.setRemoteDescription(offer_sdp)

    answer = await pc.createAnswer()
    await pc.setLocalDescription(answer)

    return {
        "session_id": session_id,
        "sdp": pc.localDescription.sdp,
        "type": pc.localDescription.type
    }

@app.websocket("/ws/transcriptions/{session_id}")
async def websocket_transcriptions(ws: WebSocket, session_id: str):
    await manager.connect(ws, session_id)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        await manager.disconnect(session_id)

app.include_router(router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=4000)