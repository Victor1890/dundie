from collections import deque
from typing import Tuple, Optional
from models import VADState
from utils import calculate_rms


class VADProcessor:
    def __init__(
        self,
        sample_rate: int,
        rms_threshold: float,
        max_phrase_chunks: int,
        min_silence_chunks: int,
        pre_roll_chunks: int,
    ):
        self._sample_rate = sample_rate
        self._rms_threshold = rms_threshold
        self._max_phrase_chunks = max_phrase_chunks
        self._min_silence_chunks = min_silence_chunks
        self._pre_roll_chunks = pre_roll_chunks

    def create_state(self):
        return VADState(
            pre_roll=deque(maxlen=self._pre_roll_chunks),
        )

    def process_chunk(
        self,
        data: bytes,
        state: VADState,
    ) -> Tuple[VADState, Optional[bytes]]:
        state.pre_roll.append(data)

        rms = calculate_rms(data)

        completed_phrase: Optional[bytes] = None

        print(
            f"RMS={rms:.0f} "
            f"STATE={state.state:<10} "
            f"SILENCE={state.silence_counter}"
        )

        if state.state == "WAITING":
            if rms >= self._rms_threshold:
                print(f"--> START PHRASE #{state.phrase_id}")
                state.state = "RECORDING"
                state.silence_counter = 0
                state.current_phrase = bytearray()

                for chunk in state.pre_roll:
                    state.current_phrase.extend(chunk)

                state.current_phrase.extend(data)

        elif state.state == "RECORDING":
            state.current_phrase.extend(data)

            if rms < self._rms_threshold or len(state.current_phrase) >= self._max_phrase_chunks * len(data):
                state.silence_counter += 1
                print(
                    f"silence "
                    f"({state.silence_counter}/"
                    f"{self._min_silence_chunks})"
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
