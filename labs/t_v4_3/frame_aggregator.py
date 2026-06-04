from typing import List, Optional

from interfaces import IFrameAggregator


class AudioFrameAggregator(IFrameAggregator):
    """
    Sliding-window frame aggregator for Mimi's 12.5 Hz clock.

    Collects arbitrary incoming WebSocket packet sizes and chunks them
    into strict 80-millisecond windows:
        24000 samples/sec * 0.080 sec = 1920 samples
        1920 samples * 2 bytes (int16) = 3840 bytes per frame
    """

    SAMPLES_PER_FRAME: int = 1920
    BYTES_PER_SAMPLE: int = 2  # int16
    BYTES_PER_FRAME: int = SAMPLES_PER_FRAME * BYTES_PER_SAMPLE

    def __init__(self) -> None:
        self._buffer: bytearray = bytearray()

    # ------------------------------------------------------------------
    # IFrameAggregator
    # ------------------------------------------------------------------

    def add_bytes(self, data: bytes) -> List[bytes]:
        """
        Buffer incoming bytes and return a list of complete 80 ms frames.

        Each frame is exactly ``BYTES_PER_FRAME`` bytes (1920 int16 samples).
        Partial data stays in the internal buffer until the next call.
        """
        self._buffer.extend(data)
        frames: List[bytes] = []

        while len(self._buffer) >= self.BYTES_PER_FRAME:
            frame = bytes(self._buffer[: self.BYTES_PER_FRAME])
            self._buffer = self._buffer[self.BYTES_PER_FRAME :]
            frames.append(frame)

        return frames

    def flush(self) -> Optional[bytes]:
        """Return any remaining bytes that did not form a complete frame."""
        if self._buffer:
            remaining = bytes(self._buffer)
            self._buffer = bytearray()
            return remaining
        return None

    def reset(self) -> None:
        """Clear the internal buffer (e.g. on user interrupt)."""
        self._buffer = bytearray()
