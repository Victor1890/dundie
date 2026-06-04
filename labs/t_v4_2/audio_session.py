import asyncio
from fastapi import WebSocket, WebSocketDisconnect

from interfaces import ISessionManager


class AudioStreamSession:
    """
    Outbound-only WebSocket session that streams raw PCM audio.

    Reads decoded audio bytes from the shared session manager queue
    (populated by the transcription endpoint) and sends them as binary
    WebSocket frames to the client.
    """

    def __init__(
        self,
        ws: WebSocket,
        session_id: str,
        session_manager: ISessionManager,
    ) -> None:
        self._ws = ws
        self._session_id = session_id
        self._manager = session_manager
        self._audio_queue = session_manager.register(session_id)
        self._active = True

    async def run(self) -> None:
        """Main loop: read audio chunks from queue, send binary to client."""
        try:
            while self._active:
                try:
                    audio_bytes = await asyncio.wait_for(
                        self._audio_queue.get(),
                        timeout=1.0,
                    )
                except asyncio.TimeoutError:
                    continue

                await self._ws.send_bytes(audio_bytes)
                self._audio_queue.task_done()

        except WebSocketDisconnect:
            print(f"[{self._session_id}] audio stream disconnected")
        except Exception as exc:
            print(f"[{self._session_id}] audio stream error: {exc}")
        finally:
            self._active = False
            self._manager.unregister(self._session_id)
            print(f"[{self._session_id}] audio stream closed")
