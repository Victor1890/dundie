from fastapi import FastAPI
from fastapi import WebSocket
from fastapi import WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from collections import deque
from faster_whisper import WhisperModel
import numpy as np
import asyncio

app = FastAPI(
    title="Whisper WebSocket API"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

SAMPLE_RATE = 16000
RMS_THRESHOLD = 800
MAX_PHRASE_CHUNKS = 150
MIN_SILENCE_CHUNKS = 5
PRE_ROLL_CHUNKS = 3

print("Loading Whisper model...")

model = WhisperModel(
    "base",
    device="cpu",
    compute_type="int8",
)

print("Whisper loaded.")


def calculate_rms(audio_bytes: bytes):
    samples = np.frombuffer(
        audio_bytes,
        dtype=np.int16,
    )

    if len(samples) == 0:
        return 0

    samples = samples.astype(np.float32)

    rms = np.sqrt(
        np.mean(samples ** 2)
    )

    return float(rms)


def bytes_to_float32(audio_bytes: bytes):

    audio = np.frombuffer(
        audio_bytes,
        dtype=np.int16,
    )

    return (
        audio.astype(np.float32)
        / 32768.0
    )


def transcribe_phrase(audio_bytes: bytes):
    audio = bytes_to_float32(audio_bytes)

    segments, info = model.transcribe(
        audio,
        language="en",
        beam_size=1,                    # Greedy decoding
        temperature=0.0,                # No fallback retries
        without_timestamps=True,        # Skip alignment math
        condition_on_previous_text=False,
        vad_filter=False,
    )

    text = " ".join(segment.text for segment in segments)

    return text.strip()


def create_vad_state():
    return {
        "state": "WAITING",
        "phrase_id": 0,
        "silence_counter": 0,
        "current_phrase": bytearray(),
        "pre_roll": deque(
            maxlen=PRE_ROLL_CHUNKS
        ),
    }


def process_audio_chunk(
    data: bytes,
    vad_state: dict,
):

    state = vad_state["state"]
    phrase_id = vad_state["phrase_id"]
    silence_counter = vad_state["silence_counter"]
    current_phrase = vad_state["current_phrase"]
    pre_roll = vad_state["pre_roll"]
    pre_roll.append(data)

    rms = calculate_rms(data)

    completed_phrase = None

    print(
        f"RMS={rms:.0f} "
        f"STATE={state:<10} "
        f"SILENCE={silence_counter}"
    )

    if state == "WAITING":
        if rms >= RMS_THRESHOLD:

            print(
                f"--> START PHRASE #{phrase_id}"
            )

            state = "RECORDING"

            silence_counter = 0

            current_phrase = bytearray()

            for chunk in pre_roll:
                current_phrase.extend(chunk)

            current_phrase.extend(data)

    elif state == "RECORDING":
        current_phrase.extend(data)

        if rms < RMS_THRESHOLD or len(current_phrase) >= MAX_PHRASE_CHUNKS * len(data):

            silence_counter += 1

            print(
                f"silence "
                f"({silence_counter}/"
                f"{MIN_SILENCE_CHUNKS})"
            )

            if (
                silence_counter
                >= MIN_SILENCE_CHUNKS
            ):

                print(
                    f"<-- END PHRASE "
                    f"#{phrase_id}"
                )

                completed_phrase = bytes(
                    current_phrase
                )

                phrase_id += 1

                state = "WAITING"

                silence_counter = 0

                current_phrase = bytearray()

        else:
            silence_counter = 0

    vad_state["state"] = state
    vad_state["phrase_id"] = phrase_id
    vad_state["silence_counter"] = silence_counter
    vad_state["current_phrase"] = current_phrase

    return (
        vad_state,
        completed_phrase,
    )


@app.websocket("/ws/transcriptions/{session_id}")
async def websocket_transcriptions(ws: WebSocket, session_id: str,):
    await ws.accept()

    print(
        f"[{session_id}] connected"
    )

    vad_state = create_vad_state()

    try:
        while True:

            data = await ws.receive_bytes()

            vad_state, completed_phrase = process_audio_chunk(data, vad_state)

            if completed_phrase:

                text = await asyncio.to_thread(transcribe_phrase, completed_phrase)

                print(
                    f"[{session_id}] "
                    f"TRANSCRIPT: {text}"
                )

                await ws.send_json(
                    {
                        "type": "transcription",
                        "text": text,
                    }
                )

    except WebSocketDisconnect:
        print(f"[{session_id}] disconnected")

    except Exception as e:
        print(f"[{session_id}] error: {e}")
    finally:
        await ws.close()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=4000,
    )
