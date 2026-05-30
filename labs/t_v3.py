from fastapi import FastAPI, WebSocket, WebSocketDisconnect, APIRouter
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path
import wave

app = FastAPI(title="Whisper WebSocket Transcription API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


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

@app.websocket("/ws/transcriptions/{session_id}")
async def websocket_transcriptions(ws: WebSocket, session_id: str):
    await manager.connect(ws, session_id)

    SAMPLE_RATE = 16000
    CHANNELS = 1
    SAMPLE_WIDTH = 2  # Int16 = 2 bytes
    
    recordings_dir = Path("recordings")
    recordings_dir.mkdir(exist_ok=True)

    wav_path = recordings_dir / f"{session_id}.wav"

    wav_file = wave.open(str(wav_path), "wb")
    wav_file.setnchannels(CHANNELS)
    wav_file.setsampwidth(SAMPLE_WIDTH)
    wav_file.setframerate(SAMPLE_RATE)

    print(f"[{session_id}] Recording started")
    
    try:
        while True:
            message = await ws.receive()

            if "bytes" in message:
                data = message["bytes"]
            elif "text" in message:
                continue  # ignore stray text frames
            else:
                continue

            wav_file.writeframes(data)
            

    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"[{session_id}] WebSocket Error: {e}")
    finally:
        await manager.disconnect(session_id)
        wav_file.close()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=4000)