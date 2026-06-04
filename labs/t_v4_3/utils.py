import numpy as np


def calculate_rms(audio_bytes: bytes) -> float:
    samples = np.frombuffer(audio_bytes, dtype=np.int16)
    if len(samples) == 0:
        return 0.0
    samples = samples.astype(np.float32)
    return float(np.sqrt(np.mean(samples ** 2)))
