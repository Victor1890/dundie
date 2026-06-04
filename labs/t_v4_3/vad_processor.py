from collections import deque
from typing import Tuple, Optional

import librosa
import numpy as np
import webrtcvad

from models import VADState
from interfaces import IVADProcessor


class VADProcessor(IVADProcessor):
    """
    Voice Activity Detection state machine backed by webrtcvad.

    Incoming WebSocket bytes are buffered internally and split into
    exact frames (10 / 20 / 30 ms) required by the WebRTC VAD engine.

    When the incoming sample rate differs from what WebRTC expects
    (8 / 16 / 32 / 48 kHz), frames are resampled on-the-fly before
    being passed to the VAD engine.

    Transitions:
        WAITING   -> (speech detected) -> RECORDING
        RECORDING -> (silence >= min)  -> WAITING  + emit completed_phrase
    """

    def __init__(
        self,
        sample_rate: int,
        vad_mode: int,
        frame_ms: int,
        max_phrase_chunks: int,
        min_silence_chunks: int,
        pre_roll_chunks: int,
        vad_sample_rate: int = 16000,
    ) -> None:
        self._sample_rate = sample_rate
        self._vad_sample_rate = vad_sample_rate
        self._max_phrase_chunks = max_phrase_chunks
        self._min_silence_chunks = min_silence_chunks
        self._pre_roll_chunks = pre_roll_chunks
        self._frame_bytes = (sample_rate * frame_ms //
                             1000) * 2  # int16 = 2 bytes/sample
        self._vad = webrtcvad.Vad(vad_mode)

    # ------------------------------------------------------------------
    # IVADProcessor
    # ------------------------------------------------------------------

    def create_state(self) -> VADState:
        return VADState(
            pre_roll=deque(maxlen=self._pre_roll_chunks),
            frame_buffer=bytearray(),
        )

    def _resample_for_vad(self, audio_bytes: bytes) -> bytes:
        """
        Downsample incoming audio to the sample rate expected by WebRTC VAD.

        WebRTC VAD only supports 8, 16, 32, or 48 kHz.  When the client
        streams at 24 kHz (Mimi native) we resample each frame to 16 kHz
        before passing it to the VAD engine.
        """
        audio = np.frombuffer(audio_bytes, dtype=np.int16).astype(
            np.float32) / 32768.0
        resampled = librosa.resample(
            audio,
            orig_sr=self._sample_rate,
            target_sr=self._vad_sample_rate,
        )
        return (resampled * 32768).astype(np.int16).tobytes()

    def is_speech(self, audio_bytes: bytes) -> bool:
        """
        Stateless check on first complete frame only.

        Fast path for interrupt detection.  No buffer side effects.
        Frames are resampled to ``_vad_sample_rate`` when necessary.
        """
        if len(audio_bytes) >= self._frame_bytes:
            try:
                frame_data = audio_bytes[: self._frame_bytes]
                if self._sample_rate != self._vad_sample_rate:
                    frame_data = self._resample_for_vad(frame_data)
                return self._vad.is_speech(frame_data, self._vad_sample_rate)
            except Exception:
                return False
        return False

    def process_chunk(self, data: bytes, state: VADState) -> Tuple[VADState, Optional[bytes]]:
        """
        Per-frame VAD state machine.

        Important: both detection and phrase assembly operate on exact VAD
        frames, not raw WebSocket chunk boundaries.
        """
        state.frame_buffer.extend(data)

        completed_phrase: Optional[bytes] = None
        frame_bytes = self._frame_bytes
        buf = state.frame_buffer
        buf_len = len(buf)
        offset = 0

        while buf_len - offset >= frame_bytes:
            frame = bytes(buf[offset: offset + frame_bytes])
            offset += frame_bytes

            state.pre_roll.append(frame)

            # Resample for VAD if sample rates differ
            vad_frame = frame
            if self._sample_rate != self._vad_sample_rate:
                vad_frame = self._resample_for_vad(frame)
            speech = self._vad.is_speech(vad_frame, self._vad_sample_rate)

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

                    for buffered_frame in state.pre_roll:
                        state.current_phrase.extend(buffered_frame)

            elif state.state == "RECORDING":
                state.current_phrase.extend(frame)

                if speech:
                    state.silence_counter = 0
                else:
                    state.silence_counter += 1
                    print(
                        f"silence "
                        f"({state.silence_counter}/{self._min_silence_chunks})"
                    )
                    if state.silence_counter >= self._min_silence_chunks:
                        print(f"<-- END PHRASE #{state.phrase_id}")
                        completed_phrase = bytes(state.current_phrase)
                        state.phrase_id += 1
                        state.state = "WAITING"
                        state.silence_counter = 0
                        state.current_phrase = bytearray()

                if (
                    not completed_phrase
                    and len(state.current_phrase)
                    >= self._max_phrase_chunks * frame_bytes
                ):
                    print(f"<-- END PHRASE #{state.phrase_id} (max length)")
                    completed_phrase = bytes(state.current_phrase)
                    state.phrase_id += 1
                    state.state = "WAITING"
                    state.silence_counter = 0
                    state.current_phrase = bytearray()

        if offset:
            state.frame_buffer = bytearray(buf[offset:])

        return state, completed_phrase
