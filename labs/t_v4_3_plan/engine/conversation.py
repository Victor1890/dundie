"""Conversation state management."""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, field
from enum import Enum, auto

from engine.llm import ConversationTurn


class Speaker(Enum):
    """Who is speaking."""

    USER = "user"
    ASSISTANT = "assistant"


class ConversationState(Enum):
    """Current state of the conversation."""

    IDLE = auto()
    USER_SPEAKING = auto()
    ASSISTANT_THINKING = auto()
    ASSISTANT_SPEAKING = auto()


@dataclass
class Turn:
    """A single conversation turn."""

    speaker: Speaker
    text: str
    timestamp: float = field(default_factory=time.time)
    duration_ms: float = 0.0


class ConversationManager:
    """Manages conversation state and history.

    Tracks turns, maintains context for LLM, and handles state transitions.
    Uses deque for efficient FIFO operations with max length.
    """

    def __init__(self, max_turns: int = 20) -> None:
        self._max_turns = max_turns
        self._history: deque[Turn] = deque(maxlen=max_turns)
        self._state: ConversationState = ConversationState.IDLE
        self._turn_start: float = 0.0

    def user_started_speaking(self) -> None:
        """Mark that user started speaking."""
        self._state = ConversationState.USER_SPEAKING
        self._turn_start = time.time()

    def user_stopped_speaking(self, transcript: str) -> Turn:
        """Mark that user stopped speaking and add turn.

        Args:
            transcript: What the user said.

        Returns:
            The created Turn.
        """
        duration_ms = (
            (time.time() - self._turn_start) * 1000 if self._turn_start else 0.0
        )

        turn = Turn(
            speaker=Speaker.USER,
            text=transcript,
            duration_ms=duration_ms,
        )
        self._history.append(turn)
        self._state = ConversationState.ASSISTANT_THINKING
        return turn

    def assistant_started_speaking(self) -> None:
        """Mark that assistant started responding."""
        self._state = ConversationState.ASSISTANT_SPEAKING
        self._turn_start = time.time()

    def assistant_stopped_speaking(self, text: str) -> Turn:
        """Mark that assistant stopped speaking and add turn.

        Args:
            text: What the assistant said.

        Returns:
            The created Turn.
        """
        duration_ms = (
            (time.time() - self._turn_start) * 1000 if self._turn_start else 0.0
        )

        turn = Turn(
            speaker=Speaker.ASSISTANT,
            text=text,
            duration_ms=duration_ms,
        )
        self._history.append(turn)
        self._state = ConversationState.IDLE
        return turn

    def get_context(self) -> list[ConversationTurn]:
        """Get conversation context for LLM.

        Returns:
            List of {"role": "...", "content": "..."} dicts.
        """
        return [
            ConversationTurn(role=turn.speaker.value, content=turn.text)
            for turn in self._history
        ]

    def reset(self) -> None:
        """Clear conversation history and reset state."""
        self._history.clear()
        self._state = ConversationState.IDLE
        self._turn_start = 0.0

    @property
    def state(self) -> ConversationState:
        """Current conversation state."""
        return self._state

    @property
    def history(self) -> list[Turn]:
        """Conversation history as list."""
        return list(self._history)

    @property
    def turn_count(self) -> int:
        """Number of turns in history."""
        return len(self._history)
