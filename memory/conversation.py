"""
Conversation session tracking.

Provides helpers for managing conversation sessions. Actual message
persistence is handled by LangGraph's MemorySaver checkpointer.
"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from utils.logger import get_logger

logger = get_logger("memory")


@dataclass
class ConversationSession:
    """Represents a conversation session with the agent."""

    thread_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    messages_count: int = 0

    def increment(self):
        """Track message count."""
        self.messages_count += 1


class ConversationManager:
    """
    Manages multiple conversation sessions.

    Each session has a unique thread_id that maps to a LangGraph
    checkpoint, enabling multi-turn conversations with memory.
    """

    def __init__(self):
        self.sessions: dict[str, ConversationSession] = {}
        self.active_session: ConversationSession | None = None

    def create_session(self) -> ConversationSession:
        """Create a new conversation session."""
        session = ConversationSession()
        self.sessions[session.thread_id] = session
        self.active_session = session
        logger.info(f"New session created: {session.thread_id}")
        return session

    def get_or_create_session(self, thread_id: str | None = None) -> ConversationSession:
        """Get an existing session or create a new one."""
        if thread_id and thread_id in self.sessions:
            self.active_session = self.sessions[thread_id]
            return self.active_session

        return self.create_session()

    def get_active_thread_id(self) -> str:
        """Get the active session's thread ID."""
        if not self.active_session:
            self.create_session()
        return self.active_session.thread_id

    def list_sessions(self) -> list[dict]:
        """List all conversation sessions."""
        return [
            {
                "thread_id": s.thread_id,
                "created_at": s.created_at,
                "messages": s.messages_count,
            }
            for s in self.sessions.values()
        ]
