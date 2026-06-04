from collections import deque
from typing import Tuple, Optional

import webrtcvad

from models import VADState
from interfaces import IVADProcessor


class VADProcessor(IVADProcessor):
    """
    Voice Activity Detection state machine backed by webrtcvad.

    Incoming WebSocket bytes are buffered internally and split into
    exact frames (10 / 20 / 30 ms) required by the WebRTC VAD engine.

    Transitions:
        WAITING   → (speech detected) → RECORDING
        RECORDING → (silence >= min)  → WAITING  + emit completed_phrase
    """

    def __init__(
        self,
        sample_rate: int,
        vad_mode: int,
        frame_ms: int,
        max_phrase_chunks: int,
        min_silence_chunks: int,
        pre_roll_chunks: int,
    ) -> None:
        self._sample_rate = sample_rate
        self._max_phrase_chunks = max_phrase_chunks
        self._min_silence_chunks = min_silence_chunks
        self._pre_roll_chunks = pre_roll_chunks
        self._frame_bytes = (sample_rate * frame_ms // 1000) * 2  # int16 = 2 bytes/sample
        self._vad = webrtcvad.Vad(vad_mode)

    # ------------------------------------------------------------------
    # IVADProcessor
    # ------------------------------------------------------------------

    def create_state(self) -> VADState:
        return VADState(
            pre_roll=deque(maxlen=self._pre_roll_chunks),
            frame_buffer=bytearray(),
        )

    def is_speech(self, audio_bytes: bytes, state: VADState) -> bool:
        """
        Buffer incoming bytes and classify each complete frame.
        Returns True if ANY frame in the batch is detected as speech.
        """
        state.frame_buffer.extend(audio_bytes)
        result = False
        
        frame_bytes = self._frame_bytes
        buffer_len = len(state.frame_buffer)
        offset = 0

        while buffer_len - offset >= frame_bytes:
            frame = bytes(state.frame_buffer[offset : offset + frame_bytes])
            if self._vad.is_speech(frame, self._sample_rate):
                result = True
            offset += frame_bytes

        if offset > 0:
            state.frame_buffer = state.frame_buffer[offset:]

        return result

    def process_chunk(self, data: bytes, state: VADState, speech: bool) -> Tuple[VADState, Optional[bytes]]:
        state.pre_roll.append(data)

        completed_phrase = None

        print(
            f"SPEECH={speech!s:<5} "
            f"STATE={state.state:<10} "
            f"SILENCE={state.silence_counter}"
        )

        if state.state == "WAITING":
            if speech:
                print(f"--> START PHRASE #{state.phrase_id}")
                state.state = "RECORDING"
                state.silence_counter = 0
                state.current_phrase = bytearray()
                for chunk in state.pre_roll:
                    state.current_phrase.extend(chunk)
                state.current_phrase.extend(data)

        elif state.state == "RECORDING":
            state.current_phrase.extend(data)

            is_max_length = len(state.current_phrase) >= self._max_phrase_chunks * len(data)

            if not speech or is_max_length:
                state.silence_counter += 1
                print(
                    f"silence ({state.silence_counter}/{self._min_silence_chunks})"
                )

                if state.silence_counter >= self._min_silence_chunks:
                    print(f"<-- END PHRASE #{state.phrase_id}")
                    completed_phrase = bytes(state.current_phrase)
                    state.phrase_id += 1
                    state.state = "WAITING"
                    state.silence_counter = 0
                    state.current_phrase = bytearray()
            else:
                state.silence_counter = 0

        return state, completed_phrase
