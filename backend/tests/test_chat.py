import json
from decimal import Decimal
from typing import Any
from unittest.mock import patch

import httpx
import pytest
import pytest_asyncio
from fastmcp.client import Client
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

from app.agent.chat_service import (
    ChatTurnResult,
    extract_message_text,
    extract_pending_confirmation,
    run_chat_turn,
)
from app.agent.state import InMemoryConversationStore
from app.core.security import create_access_token
from app.db.base import Base
from app.db.database import get_db
from app.main import app
from app.mcp_server.auth import _current_user_id
from app.mcp_server.server import mcp
from app.mcp_server.tools import cart as cart_tools
from app.mcp_server.tools import orders as order_tools
from app.mcp_server.tools import profile as profile_tools
from app.mcp_server.tools import restaurants as restaurant_tools
from app.models.dish import Dish
from app.models.restaurant import Restaurant
from app.models.user import User, UserProfile


class ScriptedChatModel(BaseChatModel):
    responses: list[AIMessage]
    call_index: int = 0
    seen_messages: list[list[BaseMessage]] = []

    @property
    def _llm_type(self) -> str:
        return "scripted-chat-model"

    def bind_tools(self, tools: Any, **kwargs: Any) -> "ScriptedChatModel":
        return self

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        self.seen_messages.append(list(messages))
        response = self.responses[self.call_index]
        self.call_index += 1
        return ChatResult(generations=[ChatGeneration(message=response)])


@pytest_asyncio.fixture
async def two_user_app():
    """HTTP test client wired to an isolated DB containing two real users."""
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with session_factory() as db:
        alice = User(email="alice@example.com", password_hash="hash-a")
        bob = User(email="bob@example.com", password_hash="hash-b")
        db.add_all([alice, bob])
        await db.flush()

        db.add_all([
            UserProfile(
                user_id=alice.id,
                city="Bengaluru",
                diet="veg",
                allergens=["peanut"],
                default_budget=600,
                address="Indiranagar, Bengaluru",
                latitude=12.9784,
                longitude=77.6408,
            ),
            Restaurant(
                id="R201",
                name="Green Bowl",
                city="Bengaluru",
                cuisine="Healthy",
                description="Fresh vegetarian bowls",
                lat=12.9716,
                lng=77.5946,
                rating=4.8,
                open_hours="09:00-22:00",
                is_open=True,
                price_band=2,
            ),
            Dish(
                id="D2001",
                restaurant_id="R201",
                name="Paneer Quinoa Bowl",
                veg_type="veg",
                jain_friendly=True,
                spice_level=1,
                allergens=["dairy"],
                price=Decimal("280.00"),
                prep_minutes=15,
                rating=4.7,
            ),
        ])
        await db.commit()

        users = {
            "alice_id": alice.id,
            "alice_token": create_access_token(alice.id),
            "bob_id": bob.id,
            "bob_token": create_access_token(bob.id),
            "session_factory": session_factory,
        }

    async def override_get_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client, users

    app.dependency_overrides.clear()
    await engine.dispose()


def test_conversation_store_enforces_ownership_and_namespaces_threads():
    store = InMemoryConversationStore()

    conv_id, thread_a = store.resolve_thread_id(user_id=1)
    assert thread_a == f"user:1:conv:{conv_id}"

    # Same owner can continue the conversation.
    same_conv, same_thread = store.resolve_thread_id(user_id=1, conversation_id=conv_id)
    assert same_conv == conv_id
    assert same_thread == thread_a

    # Another user cannot reuse an owned conversation_id.
    with pytest.raises(PermissionError, match="do not have access"):
        store.resolve_thread_id(user_id=2, conversation_id=conv_id)

    # Even in a fresh store (e.g. after restart), thread IDs remain isolated by user_id.
    fresh_store = InMemoryConversationStore()
    _, thread_b = fresh_store.resolve_thread_id(user_id=2, conversation_id=conv_id)
    assert thread_b == f"user:2:conv:{conv_id}"
    assert thread_b != thread_a


def test_extract_message_text_handles_string_and_content_blocks():
    assert extract_message_text("Hello world") == "Hello world"
    blocks = [
        {"type": "text", "text": "Line 1", "id": "lc_1"},
        {"type": "text", "text": "Line 2", "id": "lc_2"},
    ]
    assert extract_message_text(blocks) == "Line 1\nLine 2"


def test_extract_pending_confirmation_only_uses_current_turn():
    old_preview = {
        "confirmation_id": "old-confirm-1",
        "total_amount": "320.00",
    }
    new_preview = {
        "confirmation_id": "new-confirm-2",
        "total_amount": "450.00",
    }

    # Stale preview before the latest HumanMessage must not be returned.
    stale_history = [
        HumanMessage(content="Preview my order"),
        ToolMessage(
            content=[{"type": "text", "text": json.dumps({"success": True, "preview": old_preview})}],
            name="preview_order",
            tool_call_id="c1",
        ),
        AIMessage(content="Please confirm."),
        HumanMessage(content="Actually, show me restaurants."),
        AIMessage(content="Here are some restaurants."),
    ]
    assert extract_pending_confirmation(stale_history) is None

    # Failed preview_order must not produce a pending confirmation.
    failed_turn = [
        HumanMessage(content="Preview my order"),
        ToolMessage(
            content=[{"type": "text", "text": json.dumps({"success": False, "error": "Cart empty"})}],
            name="preview_order",
            tool_call_id="c2",
        ),
        AIMessage(content="Your cart is empty."),
    ]
    assert extract_pending_confirmation(failed_turn) is None

    # Valid current-turn preview_order (MCP text-block format) must be extracted.
    valid_turn = [
        HumanMessage(content="Preview my order"),
        ToolMessage(
            content=[
                {
                    "type": "text",
                    "text": json.dumps({"success": True, "preview": new_preview}),
                    "id": "lc_block",
                }
            ],
            name="preview_order",
            tool_call_id="c3",
        ),
        AIMessage(content="Total is ₹450.00. Please approve to place."),
    ]
    assert extract_pending_confirmation(valid_turn) == new_preview


@pytest.mark.asyncio
async def test_chat_endpoint_requires_valid_jwt(two_user_app):
    client, _ = two_user_app

    missing = await client.post("/api/chat", json={"message": "Hi"})
    assert missing.status_code in {401, 403}

    invalid = await client.post(
        "/api/chat",
        headers={"Authorization": "Bearer invalid-token"},
        json={"message": "Hi"},
    )
    assert invalid.status_code == 401


@pytest.mark.asyncio
async def test_chat_endpoint_rejects_blank_message(two_user_app):
    client, users = two_user_app

    response = await client.post(
        "/api/chat",
        headers={"Authorization": f"Bearer {users['alice_token']}"},
        json={"message": "   "},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_chat_endpoint_passes_user_jwt_and_blocks_cross_user_access(two_user_app):
    client, users = two_user_app
    store = InMemoryConversationStore()
    checkpointer = InMemorySaver()
    seen_calls: list[dict[str, Any]] = []

    async def fake_run_chat_turn(
        *,
        user_id: int,
        access_token: str,
        message: str,
        conversation_id: str | None = None,
    ) -> ChatTurnResult:
        resolved_id, thread_id = store.resolve_thread_id(
            user_id=user_id,
            conversation_id=conversation_id,
        )
        seen_calls.append({
            "user_id": user_id,
            "access_token": access_token,
            "message": message,
            "conversation_id": resolved_id,
            "thread_id": thread_id,
        })
        return ChatTurnResult(
            conversation_id=resolved_id,
            reply=f"Echo for user {user_id}: {message}",
        )

    with patch("app.routers.chat.run_chat_turn", side_effect=fake_run_chat_turn):
        # Alice starts a conversation.
        r1 = await client.post(
            "/api/chat",
            headers={"Authorization": f"Bearer {users['alice_token']}"},
            json={"message": "Find veg bowls"},
        )
        assert r1.status_code == 200
        body1 = r1.json()
        conv_id = body1["conversation_id"]
        assert body1["reply"] == f"Echo for user {users['alice_id']}: Find veg bowls"
        assert seen_calls[0]["access_token"] == users["alice_token"]
        assert seen_calls[0]["thread_id"] == f"user:{users['alice_id']}:conv:{conv_id}"

        # Alice continues her conversation.
        r2 = await client.post(
            "/api/chat",
            headers={"Authorization": f"Bearer {users['alice_token']}"},
            json={"message": "Show its menu", "conversation_id": conv_id},
        )
        assert r2.status_code == 200
        assert r2.json()["conversation_id"] == conv_id

        # Bob attempts to hijack Alice's conversation_id.
        r_bob = await client.post(
            "/api/chat",
            headers={"Authorization": f"Bearer {users['bob_token']}"},
            json={"message": "Read Alice's history", "conversation_id": conv_id},
        )
        assert r_bob.status_code == 403
        # Bob's rejected request must not produce a reply or execute an agent turn.
        assert len(seen_calls) == 2

    assert checkpointer is not None


@pytest.mark.asyncio
async def test_chat_endpoint_end_to_end_multi_turn_with_real_mcp(two_user_app):
    client, users = two_user_app
    session_factory = users["session_factory"]
    store = InMemoryConversationStore()
    checkpointer = InMemorySaver()
    model = ScriptedChatModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": "call_search",
                        "name": "search_restaurants",
                        "args": {"city": "Bengaluru", "search": "Green Bowl"},
                    }
                ],
            ),
            AIMessage(content="I found Green Bowl in Bengaluru."),
            AIMessage(content="Yes, we just looked at Green Bowl."),
        ],
        seen_messages=[],
    )

    async def wired_run_chat_turn(
        *,
        user_id: int,
        access_token: str,
        message: str,
        conversation_id: str | None = None,
    ) -> ChatTurnResult:
        ctx_token = _current_user_id.set(user_id)
        try:
            return await run_chat_turn(
                user_id=user_id,
                access_token=access_token,
                message=message,
                conversation_id=conversation_id,
                conversation_store=store,
                client=Client(mcp),
                model=model,
                checkpointer=checkpointer,
            )
        finally:
            _current_user_id.reset(ctx_token)

    with (
        patch.object(restaurant_tools, "AsyncSessionLocal", session_factory),
        patch.object(profile_tools, "AsyncSessionLocal", session_factory),
        patch.object(cart_tools, "AsyncSessionLocal", session_factory),
        patch.object(order_tools, "AsyncSessionLocal", session_factory),
        patch("app.routers.chat.run_chat_turn", side_effect=wired_run_chat_turn),
    ):
        r1 = await client.post(
            "/api/chat",
            headers={"Authorization": f"Bearer {users['alice_token']}"},
            json={"message": "Search Green Bowl"},
        )
        assert r1.status_code == 200
        data1 = r1.json()
        assert data1["reply"] == "I found Green Bowl in Bengaluru."
        assert data1["pending_confirmation"] is None

        conv_id = data1["conversation_id"]
        r2 = await client.post(
            "/api/chat",
            headers={"Authorization": f"Bearer {users['alice_token']}"},
            json={"message": "Which restaurant was that?", "conversation_id": conv_id},
        )
        assert r2.status_code == 200
        assert r2.json()["conversation_id"] == conv_id
        assert r2.json()["reply"] == "Yes, we just looked at Green Bowl."

        # Confirm multi-turn memory passed prior turn messages to the model.
        assert any(
            "Search Green Bowl" in str(msg.content)
            for msg in model.seen_messages[2]
        )
        # Confirm MCP tool output really came from the database.
        assert any(
            isinstance(msg, ToolMessage) and "Green Bowl" in extract_message_text(msg.content)
            for msg in model.seen_messages[1]
        )
