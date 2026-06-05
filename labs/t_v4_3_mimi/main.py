import asyncio

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from config import config
from models import WhisperConfig
from transcriber import WhisperTranscriber
from vad_processor import VADProcessor

app = FastAPI(title="Whisper WebSocket API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_transcriber = WhisperTranscriber(
    WhisperConfig(
        model_name=config.whisper_model,
        device=config.whisper_device,
        compute_type=config.whisper_compute_type,
    )
)

_vad_processor = VADProcessor(
    sample_rate=config.sample_rate,
    rms_threshold=config.rms_threshold,
    max_phrase_chunks=config.max_phrase_chunks,
    min_silence_chunks=config.min_silence_chunks,
    pre_roll_chunks=config.pre_roll_chunks,
)


@app.websocket("/ws/transcriptions/{session_id}")
async def websocket_transcriptions(ws: WebSocket, session_id: str) -> None:
    await ws.accept()
    print(f"[{session_id}] connected")

    vad_state = _vad_processor.create_state()

    try:
        while True:
            data = await ws.receive_bytes()

            vad_state, completed_phrase = _vad_processor.process_chunk(data, vad_state)

            if completed_phrase:
                text = await asyncio.to_thread(_transcriber.transcribe, completed_phrase)
                print(f"[{session_id}] TRANSCRIPT: {text}")
                await ws.send_json({"type": "transcription", "text": text})

    except WebSocketDisconnect:
        print(f"[{session_id}] disconnected")

    except Exception as e:
        print(f"[{session_id}] error: {e}")

    finally:
        await ws.close()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=config.host, port=config.port)
