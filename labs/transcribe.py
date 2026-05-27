import asyncio
import os
from concurrent.futures import ThreadPoolExecutor
from aiortc import RTCPeerConnection, RTCSessionDescription
from aiortc.contrib.media import MediaRecorder
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, APIRouter, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from faster_whisper import WhisperModel
import numpy as np

executor = ThreadPoolExecutor(max_workers=4)

def lifespan(app: FastAPI):
    print("Loading Whisper model...")
    app.state.whisper_model = WhisperModel("tiny", device="cpu", compute_type="int8")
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

def run_whisper(model: WhisperModel, file_path: str, offset: int):
    """
    Reads the file from a specific byte offset so we only 
    transcribe the newly recorded audio chunk.
    """
    try:
        # Check if file exists and has data
        if not os.path.exists(file_path) or os.path.getsize(file_path) <= offset:
            return "", offset

        current_size = os.path.getsize(file_path)
        
        # Transcribe directly from the live audio file path
        segments, _ = model.transcribe(file_path, language="en", beam_size=3)
        text = "".join([segment.text for segment in segments]).strip()
        
        return text, current_size
    except Exception as e:
        print(f"[Whisper Error]: {e}")
        return "", offset

async def file_transruption_loop(model: WhisperModel, session_id: str, file_path: str, pc: RTCPeerConnection):
    """Polls the growing WAV file every 3 seconds for new updates."""
    print(f"[Watcher] Started audio monitoring for session: {session_id}")
    await asyncio.sleep(2) # Give the recorder a moment to write initial headers
    
    byte_offset = 0
    loop = asyncio.get_running_loop()

    while pc.connectionState not in ["failed", "closed"]:
        await asyncio.sleep(3) # Process chunks every 3 seconds
        
        if not os.path.exists(file_path):
            continue

        # Offload the transcription block to our thread pool
        text, new_offset = await loop.run_in_executor(
            executor, run_whisper, model, file_path, byte_offset
        )
        
        # Only update our pointer if we successfully processed audio
        byte_offset = new_offset

        if text:
            print(f"[Transcription][{session_id}]: {text}")
            await manager.send_to(session_id, text)

@router.post("/offer")
async def offer(req: Request):
    payload_data = await req.json()
    session_id = payload_data.get("session_id")
    if not session_id or "sdp" not in payload_data:
        raise HTTPException(status_code=400, detail="Invalid payload")

    pc = RTCPeerConnection()
    storage_dir = os.path.join(os.getcwd(), "storage")
    os.makedirs(storage_dir, exist_ok=True)
    
    file_path = os.path.join(storage_dir, f"{session_id}.wav")
    recorder = MediaRecorder(file_path)
    
    @pc.on("connectionstatechange")
    async def on_connectionstatechange():
        print(f"[WebRTC][{session_id}] State: {pc.connectionState}")
        if pc.connectionState in ["failed", "closed"]:
            try:
                await recorder.stop()
                await pc.close()
            except: pass

    @pc.on("track")
    def on_track(track):
        if track.kind == "audio":
            # Pass the pristine, un-manipulated track straight to the recorder
            recorder.addTrack(track)
            
            # Start our background file watcher loop
            asyncio.create_task(
                file_transruption_loop(req.app.state.whisper_model, session_id, file_path, pc)
            )

        @track.on("ended")
        async def on_ended():
            await recorder.stop()

    offer_sdp = RTCSessionDescription(sdp=payload_data["sdp"], type=payload_data["type"])
    await pc.setRemoteDescription(offer_sdp)
    await recorder.start()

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