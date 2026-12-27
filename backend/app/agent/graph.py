from collections.abc import AsyncGenerator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

from fastmcp.client import Client
from langchain.agents import create_agent
from langchain.mcp import MCPAdapter
from langchain_core.language_models import BaseChatModel
from langchain_core.tools import BaseTool
from langchain_groq import ChatGroq
from langgraph.checkpoint.base import BaseCheckpointSaver
from pydantic import SecretStr

from app.agent.mcp_client import (
    DEFAULT_MCP_TIMEOUT_SECONDS,
    discover_mcp_tools,
    open_mcp_adapter,
)
from app.agent.persistence import default_checkpointer, get_active_checkpointer
from app.agent.prompts import GENIE_SYSTEM_PROMPT
from app.config import settings


@dataclass(frozen=True)
class GenieAgentSession:
    """Live agent bound to an open MCPAdapter connection."""

    agent: Any
    tools: tuple[BaseTool, ...]
    tool_names: tuple[str, ...]
    adapter: MCPAdapter


def get_llm() -> ChatGroq:
    """Create the configured Groq chat model from environment settings."""
    return ChatGroq(
        model=settings.GROQ_MODEL,
        temperature=0,
        api_key=SecretStr(settings.GROQ_API_KEY),
    )


def build_genie_agent(
    tools: Sequence[BaseTool],
    *,
    model: BaseChatModel | None = None,
    checkpointer: BaseCheckpointSaver[Any] | None = None,
):
    """Build the single conversational Twiggy Genie LangGraph agent."""
    if not tools:
        raise RuntimeError("Cannot build agent without any MCP tools.")

    return create_agent(
        model=model if model is not None else get_llm(),
        tools=list(tools),
        system_prompt=GENIE_SYSTEM_PROMPT,
        checkpointer=(
            checkpointer if checkpointer is not None else get_active_checkpointer()
        ),
    )


@asynccontextmanager
async def genie_agent_session(
    access_token: str | None = None,
    *,
    server_url: str | None = None,
    client: Client[Any] | None = None,
    model: BaseChatModel | None = None,
    checkpointer: BaseCheckpointSaver[Any] | None = None,
    timeout: float = DEFAULT_MCP_TIMEOUT_SECONDS,
) -> AsyncGenerator[GenieAgentSession, None]:
    """Create a Genie agent while keeping its MCP connection alive.

    Usage:
        async with genie_agent_session(access_token) as session:
            result = await session.agent.ainvoke(
                {"messages": [{"role": "user", "content": "Show restaurants"}]},
                config={"configurable": {"thread_id": "..."}},
            )
    """
    async with open_mcp_adapter(
        access_token,
        server_url=server_url,
        client=client,
        timeout=timeout,
    ) as adapter:
        tools = await discover_mcp_tools(adapter)
        agent = build_genie_agent(
            tools,
            model=model,
            checkpointer=checkpointer,
        )

        yield GenieAgentSession(
            agent=agent,
            tools=tuple(tools),
            tool_names=tuple(tool.name for tool in tools),
            adapter=adapter,
        )
