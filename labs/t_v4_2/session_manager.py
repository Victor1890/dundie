import asyncio
from typing import Optional

from interfaces import ISessionManager


class SessionManager(ISessionManager):
    """
    Manages shared state between transcription and audio WebSocket endpoints.

    Maps session_id -> audio queue so that the transcription endpoint can
    publish decoded audio and the audio endpoint can subscribe to stream
    it out to the client.
    """

    def __init__(self) -> None:
        self._audio_queues: dict[str, asyncio.Queue[bytes]] = {}

    # ------------------------------------------------------------------
    # ISessionManager
    # ------------------------------------------------------------------

    def register(self, session_id: str) -> asyncio.Queue[bytes]:
        """Create and return an audio queue for a session."""
        if session_id not in self._audio_queues:
            self._audio_queues[session_id] = asyncio.Queue()
            print(f"[SessionManager] registered session={session_id}")
        return self._audio_queues[session_id]

    def get_audio_queue(self, session_id: str) -> Optional[asyncio.Queue[bytes]]:
        """Get the audio queue for a session (used by audio endpoint)."""
        return self._audio_queues.get(session_id)

    def unregister(self, session_id: str) -> None:
        """Remove session state on disconnect."""
        if session_id in self._audio_queues:
            del self._audio_queues[session_id]
            print(f"[SessionManager] unregistered session={session_id}")
