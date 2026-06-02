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

@app.websocket("/ws/transcriptions/{session_id}")
async def websocket_transcriptions(ws: WebSocket, session_id: str):
    await ws.accept()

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
            else:
                print(f"[{session_id}] Received non-bytes message, ignoring")
                continue

            wav_file.writeframes(data)
            

    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"[{session_id}] WebSocket Error: {e}")
    finally:
        await ws.close()
        wav_file.close()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=4000)