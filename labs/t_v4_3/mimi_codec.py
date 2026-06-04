import torch
from huggingface_hub import hf_hub_download
from moshi.models import loaders

from interfaces import IMimiCodec


class MimiCodec(IMimiCodec):
    """
    Wraps Kyutai's Mimi neural audio codec (via the moshi library) for
    real-time encoding and decoding of discrete audio tokens.

    Loads the pretrained weights from the default moshi repository and
    configures the requested number of codebooks (default 32).
    """

    def __init__(self, device: str = "cpu", num_codebooks: int = 32):
        self._device = device
        self._num_codebooks = num_codebooks

        print(f"Loading Mimi model on {device}...")
        mimi_weight = hf_hub_download(loaders.DEFAULT_REPO, loaders.MIMI_NAME)
        self._model = loaders.get_mimi(mimi_weight, device=device)
        self._model.set_num_codebooks(num_codebooks)
        print(
            f"Mimi loaded  sample_rate={self.sample_rate}  codebooks={num_codebooks}")

    @property
    def sample_rate(self):
        return self._model.sample_rate

    def encode(self, audio: torch.Tensor) -> torch.Tensor:
        """
        Encode a raw audio waveform into discrete codebook indices.

        Args:
            audio: ``(batch, channels, samples)`` float tensor.

        Returns:
            ``codes: (batch, num_quantizers, frames)`` long tensor.
        """
        with torch.no_grad():
            return self._model.encode(audio)

    def decode(self, codes: torch.Tensor):
        """
        Decode discrete codebook indices back into a continuous waveform.

        Args:
            codes: ``(batch, num_quantizers, frames)`` long tensor.

        Returns:
            ``audio: (batch, samples)`` float tensor.
        """
        with torch.no_grad():
            return self._model.decode(codes)

    def reset_state(self):
        """Reset any internal streaming state (e.g. on conversation interrupt)."""
        if hasattr(self._model, "reset_state"):
            self._model.reset_state()
