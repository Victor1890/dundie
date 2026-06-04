from session import WebSocketSession
from vad_processor import VADProcessor
from transcriber import WhisperTranscriber
from frame_aggregator import AudioFrameAggregator
from mimi_codec import MimiCodec
from models import WhisperConfig
from config import config
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI, WebSocket
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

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
    vad_mode=config.vad_mode,
    frame_ms=config.frame_ms,
    max_phrase_chunks=config.max_phrase_chunks,
    min_silence_chunks=config.min_silence_chunks,
    pre_roll_chunks=config.pre_roll_chunks,
    vad_sample_rate=config.vad_sample_rate,
)

_aggregator = AudioFrameAggregator()

_mimi_codec = MimiCodec(
    device=config.mimi_device,
    num_codebooks=config.mimi_num_codebooks,
)


@app.websocket("/ws/transcriptions/{session_id}")
async def websocket_transcriptions(ws: WebSocket, session_id: str) -> None:
    await ws.accept()
    print(f"[{session_id}] connected")

    session = WebSocketSession(
        ws=ws,
        session_id=session_id,
        transcriber=_transcriber,
        vad_processor=_vad_processor,
        frame_aggregator=_aggregator,
        mimi_codec=_mimi_codec,
    )

    await session.run()

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=config.host, port=config.port)
