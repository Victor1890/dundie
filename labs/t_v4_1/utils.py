import asyncio
from numba import np


def calculate_rms(audio_bytes: bytes):
    samples = np.frombuffer(audio_bytes, dtype=np.int16).astype(np.float32)
    if len(samples) == 0:
        return 0.0
    return float(np.sqrt(np.mean(samples ** 2)))


def flush_queue(q: asyncio.Queue) -> int:
    """Drain all pending items from a queue. Returns count removed."""
    count = 0
    while True:
        try:
            q.get_nowait()
            q.task_done()
            count += 1
        except asyncio.QueueEmpty:
            break
    return count
