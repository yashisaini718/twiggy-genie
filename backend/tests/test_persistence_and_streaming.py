import json
from decimal import Decimal
from typing import Any
from unittest.mock import patch

import groq
import httpx
import pytest
import pytest_asyncio
from fastmcp.client import Client
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

from app.agent import (
    InMemoryConversationStore,
    agent_persistence_lifespan,
    run_chat_turn,
    stream_chat_turn,
)
from app.core.security import create_access_token
from app.db.base import Base
from app.db.database import get_db
from app.main import app
from app.mcp_server import helper as mcp_helper
from app.mcp_server.auth import _current_user_id
from app.mcp_server.server import mcp
from app.mcp_server.tools import cart as cart_tools
from app.mcp_server.tools import orders as order_tools
from app.mcp_server.tools import profile as profile_tools
from app.mcp_server.tools import restaurants as restaurant_tools
from app.models.dish import Dish
from app.models.restaurant import Restaurant
from app.models.user import User, UserProfile


class ScriptedPersistentModel(BaseChatModel):
    responses: list[AIMessage]
    call_index: int = 0
    seen_messages: list[list[BaseMessage]] = []

    @property
    def _llm_type(self) -> str:
        return "scripted-persistent-model"

    def bind_tools(self, tools: Any, **kwargs: Any) -> "ScriptedPersistentModel":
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


class ScriptedStreamingModel(BaseChatModel):
    chunks: list[str]

    @property
    def _llm_type(self) -> str:
        return "scripted-streaming-model"

    def bind_tools(self, tools: Any, **kwargs: Any) -> "ScriptedStreamingModel":
        return self

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        return ChatResult(
            generations=[ChatGeneration(message=AIMessage(content="".join(self.chunks)))]
        )

    def _stream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ):
        for piece in self.chunks:
            yield ChatGenerationChunk(message=AIMessageChunk(content=piece))


@pytest_asyncio.fixture
async def stream_app():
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
        alice = User(email="alice-s@example.com", password_hash="ha")
        bob = User(email="bob-s@example.com", password_hash="hb")
        db.add_all([alice, bob])
        await db.flush()
        db.add_all([
            UserProfile(
                user_id=alice.id,
                city="Bengaluru",
                diet="veg",
                allergens=[],
                default_budget=500,
                address="MG Road, Bengaluru",
                latitude=12.975,
                longitude=77.606,
            ),
            Restaurant(
                id="R501",
                name="Dosa Plaza",
                city="Bengaluru",
                cuisine="South Indian",
                description="Crispy dosas",
                lat=12.9716,
                lng=77.5946,
                rating=4.6,
                open_hours="08:00-22:00",
                is_open=True,
                price_band=2,
            ),
            Dish(
                id="D5001",
                restaurant_id="R501",
                name="Masala Dosa",
                veg_type="veg",
                jain_friendly=False,
                spice_level=1,
                allergens=[],
                price=Decimal("120.00"),
                prep_minutes=10,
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
    with (
        patch.object(restaurant_tools, "AsyncSessionLocal", session_factory),
        patch.object(profile_tools, "AsyncSessionLocal", session_factory),
        patch.object(cart_tools, "AsyncSessionLocal", session_factory),
        patch.object(order_tools, "AsyncSessionLocal", session_factory),
    ):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            yield client, users

    app.dependency_overrides.clear()
    await engine.dispose()


def _parse_sse(body: str) -> list[tuple[str, dict[str, Any]]]:
    events: list[tuple[str, dict[str, Any]]] = []
    for block in body.strip().split("\n\n"):
        if not block.strip():
            continue
        event_name = ""
        data_line = ""
        for line in block.splitlines():
            if line.startswith("event: "):
                event_name = line[len("event: ") :]
            elif line.startswith("data: "):
                data_line = line[len("data: ") :]
        if event_name and data_line:
            events.append((event_name, json.loads(data_line)))
    return events


def test_profile_tool_reuses_shared_verified_user_helper():
    assert profile_tools.get_verified_user_id is mcp_helper.get_verified_user_id


@pytest.mark.asyncio
async def test_sqlite_persistence_survives_restart_and_blocks_cross_user(tmp_path):
    db_path = str(tmp_path / "test_checkpoints.db")
    model = ScriptedPersistentModel(
        responses=[
            AIMessage(content="Got it, I will remember Masala Dosa."),
            AIMessage(content="You mentioned Masala Dosa earlier."),
        ],
        seen_messages=[],
    )

    # First simulated server lifetime.
    async with agent_persistence_lifespan(db_path):
        turn1 = await run_chat_turn(
            user_id=1,
            access_token="unused-in-process",
            message="My favorite dish is Masala Dosa.",
            client=Client(mcp),
            model=model,
        )
        conv_id = turn1.conversation_id

    # Second simulated server lifetime (fresh saver & ownership store).
    async with agent_persistence_lifespan(db_path):
        turn2 = await run_chat_turn(
            user_id=1,
            access_token="unused-in-process",
            message="What dish did I mention?",
            conversation_id=conv_id,
            client=Client(mcp),
            model=model,
        )
        assert turn2.conversation_id == conv_id
        assert any(
            "My favorite dish is Masala Dosa." in str(m.content)
            for m in model.seen_messages[1]
        )

        # User 2 must still be blocked from User 1's conversation after restart.
        with pytest.raises(PermissionError, match="do not have access"):
            await run_chat_turn(
                user_id=2,
                access_token="unused-in-process",
                message="Steal history",
                conversation_id=conv_id,
                client=Client(mcp),
                model=model,
            )


@pytest.mark.asyncio
async def test_chat_stream_emits_sse_events_and_enforces_ownership(stream_app):
    client, users = stream_app
    store = InMemoryConversationStore()

    async def fake_resolve(*, user_id: int, conversation_id: str | None = None, conversation_store=None):
        return await store.aresolve_thread_id(user_id=user_id, conversation_id=conversation_id)

    async def wired_stream(**kwargs):
        ctx = _current_user_id.set(kwargs["user_id"])
        try:
            async for item in stream_chat_turn(
                client=Client(mcp),
                model=ScriptedStreamingModel(chunks=["Hello ", "from ", "Genie!"]),
                **kwargs,
            ):
                yield item
        finally:
            _current_user_id.reset(ctx)

    with (
        patch("app.routers.chat.resolve_user_conversation", side_effect=fake_resolve),
        patch("app.routers.chat.stream_chat_turn", side_effect=wired_stream),
    ):
        response = await client.post(
            "/api/chat/stream",
            headers={"Authorization": f"Bearer {users['alice_token']}"},
            json={"message": "Say hi"},
        )
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")

        events = _parse_sse(response.text)
        assert events[0][0] == "meta"
        conv_id = events[0][1]["conversation_id"]
        token_text = "".join(data["text"] for name, data in events if name == "token")
        assert token_text == "Hello from Genie!"
        assert events[-1][0] == "done"
        assert events[-1][1]["conversation_id"] == conv_id
        assert events[-1][1]["reply"] == "Hello from Genie!"

        # Cross-user stream attempt must return HTTP 403 directly (not a 200 stream).
        blocked = await client.post(
            "/api/chat/stream",
            headers={"Authorization": f"Bearer {users['bob_token']}"},
            json={"message": "Hijack", "conversation_id": conv_id},
        )
        assert blocked.status_code == 403


@pytest.mark.asyncio
async def test_chat_maps_groq_errors_to_clean_http_statuses(stream_app):
    client, users = stream_app
    dummy_req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    dummy_resp = httpx.Response(429, request=dummy_req)

    with patch(
        "app.routers.chat.run_chat_turn",
        side_effect=groq.RateLimitError("rate limited", response=dummy_resp, body=None),
    ):
        r429 = await client.post(
            "/api/chat",
            headers={"Authorization": f"Bearer {users['alice_token']}"},
            json={"message": "Hi"},
        )
        assert r429.status_code == 429
        assert "rate-limited" in r429.json()["detail"].lower()

    with patch(
        "app.routers.chat.run_chat_turn",
        side_effect=groq.APITimeoutError(request=dummy_req),
    ):
        r504 = await client.post(
            "/api/chat",
            headers={"Authorization": f"Bearer {users['alice_token']}"},
            json={"message": "Hi"},
        )
        assert r504.status_code == 504

    with patch(
        "app.routers.chat.run_chat_turn",
        side_effect=groq.APIError("upstream failure", request=dummy_req, body=None),
    ):
        r502 = await client.post(
            "/api/chat",
            headers={"Authorization": f"Bearer {users['alice_token']}"},
            json={"message": "Hi"},
        )
        assert r502.status_code == 502
        assert "upstream failure" not in r502.json()["detail"]
