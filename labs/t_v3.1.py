from fastapi import FastAPI, WebSocket, WebSocketDisconnect, APIRouter
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path
import numpy as np
import wave
from collections import deque

app = FastAPI(title="Whisper WebSocket Transcription API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

SAMPLE_RATE = 16000
CHANNELS = 1
SAMPLE_WIDTH = 2
RMS_THRESHOLD = 800
MIN_SILENCE_CHUNKS = 5
PRE_ROLL_CHUNKS = 3

def calculate_rms(audio_bytes: bytes):
    samples = np.frombuffer(
        audio_bytes,
        dtype=np.int16
    )

    if len(samples) == 0:
        return 0

    samples = samples.astype(np.float32)

    rms = np.sqrt(
        np.mean(samples ** 2)
    )

    return float(rms)

def save_phrase(
    session_id: str,
    phrase_id: int,
    audio_bytes: bytes,
):
    recordings_dir = Path("recordings/phrases_socket_vad")
    recordings_dir.mkdir(exist_ok=True, parents=True)

    output_file = (
        recordings_dir
        / f"{session_id}_phrase_{phrase_id}.wav"
    )

    with wave.open(str(output_file), "wb") as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(SAMPLE_WIDTH)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(audio_bytes)

    print(f"Saved: {output_file}")

def create_vad_state():
    return {
        "state": "WAITING",
        "phrase_id": 0,
        "silence_counter": 0,
        "current_phrase": bytearray(),
        "pre_roll": deque(maxlen=PRE_ROLL_CHUNKS),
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

    # =====================================
    # WAITING
    # =====================================

    if state == "WAITING":

        if rms >= RMS_THRESHOLD:

            print(
                f"--> START PHRASE #{phrase_id}"
            )

            state = "RECORDING"

            silence_counter = 0

            current_phrase = bytearray()

            # include previous chunks
            for chunk in pre_roll:
                current_phrase.extend(chunk)

            current_phrase.extend(data)

    # =====================================
    # RECORDING
    # =====================================

    elif state == "RECORDING":

        current_phrase.extend(data)

        if rms < RMS_THRESHOLD:

            silence_counter += 1

            print(
                f"    silence chunk "
                f"({silence_counter}/"
                f"{MIN_SILENCE_CHUNKS})"
            )

            if (
                silence_counter
                >= MIN_SILENCE_CHUNKS
            ):
                print(
                    f"<-- END PHRASE #{phrase_id}"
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

    return vad_state, completed_phrase

    
@app.websocket("/ws/transcriptions/{session_id}")
async def websocket_transcriptions(ws: WebSocket, session_id: str):
    await ws.accept()

    print(f"[{session_id}] WebSocket connected")
    
    vad_state = create_vad_state()

    try:
       while True:
           data = await ws.receive_bytes()
           
           vad_state, completed_phrase = process_audio_chunk(
                data,
                vad_state,
           )
           
           if completed_phrase:
               
               phrase_id = vad_state["phrase_id"] - 1
               
               save_phrase(
                   session_id=session_id,
                   phrase_id=phrase_id,
                   audio_bytes=completed_phrase
                )
           
    except WebSocketDisconnect:
        print(
            f"[{session_id}] Disconnected"
        )
    except Exception as e:
        print(f"[{session_id}] WebSocket Error: {e}")
    finally:
        await ws.close()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=4000)