from decimal import Decimal
from typing import Any
from unittest.mock import patch

import pytest
import pytest_asyncio
from fastmcp.client import Client
from fastmcp.client.auth import BearerAuth
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

from app.agent import (
    BLOCKED_AGENT_TOOLS,
    build_mcp_client,
    discover_mcp_tools,
    genie_agent_session,
    get_llm,
    open_mcp_adapter,
)
from app.config import settings
from app.core.security import create_access_token
from app.db.base import Base
from app.mcp_server.auth import (
    MCPAuthMiddleware,
    _current_user_id,
    get_authenticated_user_id,
)
from app.mcp_server.server import mcp
from app.mcp_server.tools import cart as cart_tools
from app.mcp_server.tools import orders as order_tools
from app.mcp_server.tools import profile as profile_tools
from app.mcp_server.tools import restaurants as restaurant_tools
from app.models.dish import Dish
from app.models.restaurant import Restaurant
from app.models.user import User, UserProfile

EXPECTED_AGENT_TOOLS = {
    "search_restaurants",
    "search_dishes",
    "get_menu",
    "get_my_profile",
    "update_my_profile",
    "add_to_cart",
    "view_cart",
    "clear_cart",
    "preview_order",
    "track_order",
    "cancel_order",
}


class ScriptedToolCallingModel(BaseChatModel):
    """Minimal deterministic chat model for testing LangGraph + MCP without Groq."""

    responses: list[AIMessage]
    call_index: int = 0
    seen_messages: list[list[BaseMessage]] = []

    @property
    def _llm_type(self) -> str:
        return "scripted-test-model"

    def bind_tools(self, tools: Any, **kwargs: Any) -> "ScriptedToolCallingModel":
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
async def seeded_mcp_db():
    """Isolated in-memory database wired into the MCP tool modules."""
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
        user = User(
            email="agent-test@example.com",
            password_hash="test-password-hash",
        )
        db.add(user)
        await db.flush()

        profile = UserProfile(
            user_id=user.id,
            city="Bengaluru",
            diet="veg",
            allergens=["peanut"],
            default_budget=500,
            address="MG Road, Bengaluru",
            latitude=12.975,
            longitude=77.606,
        )
        restaurant = Restaurant(
            id="R101",
            name="Chaat Hub 1",
            city="Bengaluru",
            cuisine="Street Food",
            description="Authentic chaat",
            lat=12.9716,
            lng=77.5946,
            rating=4.6,
            open_hours="10:00-23:00",
            is_open=True,
            price_band=2,
        )
        dish = Dish(
            id="D1001",
            restaurant_id="R101",
            name="Pani Puri",
            veg_type="veg",
            jain_friendly=True,
            spice_level=2,
            allergens=["gluten"],
            price=Decimal("120.00"),
            prep_minutes=10,
            rating=4.7,
        )
        db.add_all([profile, restaurant, dish])
        await db.commit()
        user_id = user.id

    with (
        patch.object(restaurant_tools, "AsyncSessionLocal", session_factory),
        patch.object(profile_tools, "AsyncSessionLocal", session_factory),
        patch.object(cart_tools, "AsyncSessionLocal", session_factory),
        patch.object(order_tools, "AsyncSessionLocal", session_factory),
    ):
        yield user_id

    await engine.dispose()


def test_build_mcp_client_validates_token():
    with pytest.raises(ValueError, match="access token"):
        build_mcp_client("")

    with pytest.raises(ValueError, match="access token"):
        build_mcp_client("   ")


def test_build_mcp_client_sets_bearer_auth():
    client = build_mcp_client(
        "sample-jwt-token",
        server_url="http://localhost:8000/mcp",
    )
    assert isinstance(client.transport.auth, BearerAuth)


def test_get_llm_uses_configured_groq_model(monkeypatch):
    monkeypatch.setattr(settings, "GROQ_MODEL", "llama-test-model")
    monkeypatch.setattr(settings, "GROQ_API_KEY", "test-groq-key")

    llm = get_llm()
    assert llm.model_name == "llama-test-model"


@pytest.mark.asyncio
async def test_mcp_tool_discovery_and_place_order_exclusion():
    server_tools = await mcp.list_tools()
    server_tool_names = {tool.name for tool in server_tools}
    assert EXPECTED_AGENT_TOOLS | BLOCKED_AGENT_TOOLS == server_tool_names

    async with open_mcp_adapter(client=Client(mcp)) as adapter:
        assert isinstance(adapter.client, Client)
        assert adapter.client.is_connected() is True
        tools = await discover_mcp_tools(adapter)
        tool_names = {tool.name for tool in tools}

        assert tool_names == EXPECTED_AGENT_TOOLS
        assert "place_order" not in tool_names
        assert adapter.client.is_connected() is True

    assert isinstance(adapter.client, Client)
    assert adapter.client.is_connected() is False


@pytest.mark.asyncio
async def test_discover_mcp_tools_raises_when_all_excluded():
    all_names = {tool.name for tool in await mcp.list_tools()}

    async with open_mcp_adapter(client=Client(mcp)) as adapter:
        with pytest.raises(RuntimeError, match="No usable MCP tools"):
            await discover_mcp_tools(adapter, excluded_tools=all_names)


@pytest.mark.asyncio
async def test_agent_executes_real_mcp_tool_while_keeping_connection_alive(
    seeded_mcp_db,
):
    user_id = seeded_mcp_db
    model = ScriptedToolCallingModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": "call_1",
                        "name": "search_restaurants",
                        "args": {"city": "Bengaluru", "search": "Chaat Hub 1"},
                    }
                ],
            ),
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": "call_2",
                        "name": "get_menu",
                        "args": {"restaurant_id": "R101"},
                    }
                ],
            ),
            AIMessage(content="Chaat Hub 1 serves Pani Puri for ₹120.00."),
        ],
        seen_messages=[],
    )
    checkpointer = InMemorySaver()
    token = _current_user_id.set(user_id)

    try:
        async with genie_agent_session(
            client=Client(mcp),
            model=model,
            checkpointer=checkpointer,
        ) as session:
            assert isinstance(session.adapter.client, Client)
            assert session.adapter.client.is_connected() is True
            assert set(session.tool_names) == EXPECTED_AGENT_TOOLS
            assert "place_order" not in session.tool_names

            result = await session.agent.ainvoke(
                {
                    "messages": [
                        {
                            "role": "user",
                            "content": "Show me the menu of Chaat Hub 1.",
                        }
                    ]
                },
                config={"configurable": {"thread_id": "stage1-test-thread"}},
            )

            # Connection must remain open throughout and after agent execution.
            assert isinstance(session.adapter.client, Client)
            assert session.adapter.client.is_connected() is True

        # Connection must be cleanly closed after leaving the session context.
        assert isinstance(session.adapter.client, Client)
        assert session.adapter.client.is_connected() is False
    finally:
        _current_user_id.reset(token)

    tool_messages = [m for m in result["messages"] if m.type == "tool"]
    assert len(tool_messages) == 2
    assert "Chaat Hub 1" in str(tool_messages[0].content)
    assert "Pani Puri" in str(tool_messages[1].content)
    assert "120.00" in str(tool_messages[1].content)
    assert result["messages"][-1].content == "Chaat Hub 1 serves Pani Puri for ₹120.00."


@pytest.mark.asyncio
async def test_agent_keeps_multi_turn_memory_per_thread():
    model = ScriptedToolCallingModel(
        responses=[
            AIMessage(content="I noted that you prefer Jain food."),
            AIMessage(content="Your preference is Jain food."),
        ],
        seen_messages=[],
    )
    checkpointer = InMemorySaver()

    async with genie_agent_session(
        client=Client(mcp),
        model=model,
        checkpointer=checkpointer,
    ) as session:
        config = {"configurable": {"thread_id": "memory-thread-1"}}
        await session.agent.ainvoke(
            {"messages": [{"role": "user", "content": "I prefer Jain food."}]},
            config=config,
        )
        await session.agent.ainvoke(
            {"messages": [{"role": "user", "content": "What did I say I prefer?"}]},
            config=config,
        )

    second_turn_messages = model.seen_messages[1]
    assert any(
        "I prefer Jain food." in str(message.content)
        for message in second_turn_messages
    )


@pytest.mark.asyncio
async def test_mcp_auth_middleware_enforces_jwt_and_sets_user_context():
    from starlette.responses import JSONResponse

    captured: dict[str, Any] = {}

    async def inner_app(scope, receive, send):
        captured["user_id"] = get_authenticated_user_id()
        response = JSONResponse({"ok": True, "user_id": captured["user_id"]})
        await response(scope, receive, send)

    protected = MCPAuthMiddleware(inner_app)

    async def run_request(headers: dict[str, str]):
        scope = {
            "type": "http",
            "method": "POST",
            "path": "/mcp",
            "headers": [
                (key.lower().encode(), value.encode())
                for key, value in headers.items()
            ],
        }
        status_holder: dict[str, Any] = {}

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message):
            if message["type"] == "http.response.start":
                status_holder["status"] = message["status"]

        await protected(scope, receive, send)
        return status_holder["status"]

    assert await run_request({}) == 401
    assert await run_request({"Authorization": "Bearer not-a-valid-jwt"}) == 401

    valid_token = create_access_token(user_id=42)
    assert await run_request({"Authorization": f"Bearer {valid_token}"}) == 200
    assert captured["user_id"] == 42
    # ContextVar must be reset after the request completes so identity cannot leak.
    assert _current_user_id.get() is None
