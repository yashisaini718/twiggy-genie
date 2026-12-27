from datetime import datetime, timezone
from typing import Protocol
from uuid import uuid4

import aiosqlite


class ConversationStore(Protocol):
    """Replaceable storage interface mapping conversations to owning users."""

    async def aresolve_thread_id(
        self,
        user_id: int,
        conversation_id: str | None = None,
    ) -> tuple[str, str]:
        """Return ``(conversation_id, namespaced_thread_id)`` for ``user_id``.

        Must raise ``PermissionError`` if ``conversation_id`` belongs to
        another user.
        """
        ...


def _normalize_conversation_id(conversation_id: str | None) -> tuple[str, bool]:
    if conversation_id is None:
        return uuid4().hex, True
    conv_id = conversation_id.strip()
    if not conv_id:
        raise ValueError("conversation_id cannot be empty.")
    return conv_id, False


def _make_thread_id(user_id: int, conversation_id: str) -> str:
    return f"user:{user_id}:conv:{conversation_id}"


class InMemoryConversationStore:
    """In-memory conversation ownership registry for development and tests.

    Always namespaces LangGraph ``thread_id`` values by ``user_id`` so
    checkpoint storage remains structurally isolated per user even if the
    registry is reset or replaced.
    """

    def __init__(self) -> None:
        self._owners: dict[str, int] = {}

    def resolve_thread_id(
        self,
        user_id: int,
        conversation_id: str | None = None,
    ) -> tuple[str, str]:
        if user_id <= 0:
            raise ValueError("Invalid user ID.")

        conv_id, _ = _normalize_conversation_id(conversation_id)

        owner_id = self._owners.get(conv_id)
        if owner_id is not None and owner_id != user_id:
            raise PermissionError("You do not have access to this conversation.")

        if owner_id is None:
            self._owners[conv_id] = user_id

        return conv_id, _make_thread_id(user_id, conv_id)

    async def aresolve_thread_id(
        self,
        user_id: int,
        conversation_id: str | None = None,
    ) -> tuple[str, str]:
        return self.resolve_thread_id(user_id=user_id, conversation_id=conversation_id)


class SqliteConversationStore:
    """SQLite-backed conversation ownership registry that survives restarts.

    Stores ``conversation_id -> user_id`` atomically in the agent checkpoint
    database while still namespacing every LangGraph ``thread_id`` by user.
    """

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path

    async def setup(self) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS agent_conversations (
                    conversation_id TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            await db.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_agent_conversations_user_id
                ON agent_conversations (user_id)
                """
            )
            await db.commit()

    async def aresolve_thread_id(
        self,
        user_id: int,
        conversation_id: str | None = None,
    ) -> tuple[str, str]:
        if user_id <= 0:
            raise ValueError("Invalid user ID.")

        conv_id, _ = _normalize_conversation_id(conversation_id)
        created_at = datetime.now(timezone.utc).isoformat()

        async with aiosqlite.connect(self.db_path) as db:
            # Atomic claim avoids TOCTOU races if two users supply the same ID.
            await db.execute(
                """
                INSERT OR IGNORE INTO agent_conversations
                    (conversation_id, user_id, created_at)
                VALUES (?, ?, ?)
                """,
                (conv_id, user_id, created_at),
            )
            cursor = await db.execute(
                """
                SELECT user_id FROM agent_conversations
                WHERE conversation_id = ?
                """,
                (conv_id,),
            )
            row = await cursor.fetchone()
            await db.commit()

        if row is None or int(row[0]) != user_id:
            raise PermissionError("You do not have access to this conversation.")

        return conv_id, _make_thread_id(user_id, conv_id)


default_conversation_store: ConversationStore = InMemoryConversationStore()
