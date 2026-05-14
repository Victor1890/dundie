import asyncio
import os
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from aiortc import RTCPeerConnection, RTCSessionDescription
from aiortc.contrib.media import MediaRecorder

router = APIRouter(prefix="/ws", tags=["signaling"])
pcs = {}
recorders = {}

async def process_completed_audio(file_path: str):
    """Callback function triggered when the recorder is 100% finished"""
    print(f"[Recorder] File is fully saved and closed at: {file_path}")
    
    if os.path.exists(file_path):
        file_size = os.path.getsize(file_path)
        print(f"[Recorder] Processing complete WAV file. Size: {file_size} bytes")
        # TODO: Trigger Whisper ASR or move file to external storage here

@router.websocket("/webrtc-signaling")
async def signaling_endpoint(websocket: WebSocket):
    await websocket.accept()
    session_id = None
    file_path = None

    try:
        while True:
            data = await websocket.receive_json()
            msg_type = data.get("type")
            session_id = data.get("sessionId")

            if msg_type == "webrtc.offer":
                pc = RTCPeerConnection()
                pcs[session_id] = pc
                
                # Define file path
                # pwd equivalent to python's os.getcwd() which is the root of the project where main.py is located
                cwd = os.getcwd()
                storage_dir = f"{cwd}/storage"
                os.makedirs(storage_dir, exist_ok=True)  # Ensure storage directory exists
                file_path = f"{storage_dir}/{session_id}.wav"
                recorder = MediaRecorder(file_path)
                recorders[session_id] = recorder

                @pc.on("track")
                def on_track(track):
                    if track.kind == "audio":
                        recorder.addTrack(track)
                        asyncio.create_task(recorder.start())

                offer = RTCSessionDescription(sdp=data["sdp"], type="offer")
                await pc.setRemoteDescription(offer)
                answer = await pc.createAnswer()
                await pc.setLocalDescription(answer)

                await websocket.send_json({
                    "type": "webrtc.answer",
                    "sdp": pc.localDescription.sdp,
                    "sessionId": session_id
                })

            elif msg_type == "control" and data.get("action") == "stop":
                # Explicit close signal from client instead of connection drop
                break

    except WebSocketDisconnect:
        print(f"[Signaling] Client disconnected via WebSocket closure for session {session_id}")
        
    finally:
        # ---------------------------------------------------------------------
        # CLEANUP: This block runs when the client leaves or explicit stop hits
        # ---------------------------------------------------------------------
        if session_id:
            # 1. Stop recorder (Flushes buffers to disk and writes final headers)
            if session_id in recorders:
                print(f"[Recorder] Stopping recording for session {session_id}...")
                await recorders[session_id].stop() 
                del recorders[session_id]
                
                # 2. At this exact line, the recorder is officially FINISHED
                asyncio.create_task(process_completed_audio(file_path))

            # 3. Clean up the WebRTC PeerConnection
            if session_id in pcs:
                await pcs[session_id].close()
                del pcs[session_id]
