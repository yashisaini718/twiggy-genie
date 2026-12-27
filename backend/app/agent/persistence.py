from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from app.agent.state import (
    ConversationStore,
    SqliteConversationStore,
    default_conversation_store,
)
from app.config import settings

# Default in-memory saver used outside FastAPI lifespan (e.g. unit tests).
default_checkpointer: BaseCheckpointSaver[Any] = InMemorySaver()

_active_checkpointer: BaseCheckpointSaver[Any] = default_checkpointer
_active_conversation_store: ConversationStore = default_conversation_store


def get_active_checkpointer() -> BaseCheckpointSaver[Any]:
    return _active_checkpointer


def get_active_conversation_store() -> ConversationStore:
    return _active_conversation_store


@asynccontextmanager
async def agent_persistence_lifespan(
    db_path: str | None = None,
) -> AsyncGenerator[tuple[BaseCheckpointSaver[Any], SqliteConversationStore], None]:
    """Activate persistent SQLite checkpointing and conversation ownership.

    Restores the previous in-memory defaults when the context exits.
    """
    global _active_checkpointer, _active_conversation_store

    target_path = (db_path or settings.AGENT_CHECKPOINT_DB_PATH).strip()
    if not target_path:
        raise ValueError("AGENT_CHECKPOINT_DB_PATH must be non-empty.")

    previous_checkpointer = _active_checkpointer
    previous_store = _active_conversation_store

    async with AsyncSqliteSaver.from_conn_string(target_path) as saver:
        await saver.setup()
        store = SqliteConversationStore(target_path)
        await store.setup()

        _active_checkpointer = saver
        _active_conversation_store = store
        try:
            yield saver, store
        finally:
            _active_checkpointer = previous_checkpointer
            _active_conversation_store = previous_store
