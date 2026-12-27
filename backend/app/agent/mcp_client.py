from collections.abc import AsyncGenerator, Collection
from contextlib import asynccontextmanager
from typing import Any

from fastmcp.client import Client
from langchain.mcp import MCPAdapter
from langchain_core.tools import BaseTool

from app.config import settings

# Never expose autonomous order placement to the LLM.
# Orders must be approved through a trusted frontend action.
BLOCKED_AGENT_TOOLS: frozenset[str] = frozenset({"place_order"})

DEFAULT_MCP_TIMEOUT_SECONDS: float = 30.0


def build_mcp_client(
    access_token: str,
    *,
    server_url: str | None = None,
    timeout: float = DEFAULT_MCP_TIMEOUT_SECONDS,
) -> Client[Any]:
    """Create a FastMCP HTTP client authenticated with the user's JWT."""
    token = access_token.strip()
    if not token:
        raise ValueError("A non-empty JWT access token is required.")

    target_url = (server_url or settings.MCP_SERVER_URL).strip()
    if not target_url:
        raise ValueError("MCP_SERVER_URL must be configured.")

    return Client(
        target_url,
        auth=token,
        timeout=timeout,
    )


@asynccontextmanager
async def open_mcp_adapter(
    access_token: str | None = None,
    *,
    server_url: str | None = None,
    client: Client[Any] | None = None,
    timeout: float = DEFAULT_MCP_TIMEOUT_SECONDS,
) -> AsyncGenerator[MCPAdapter, None]:
    """Keep an MCPAdapter connection alive for the duration of the context.

    Pass ``client`` directly only for in-process tests or custom transports;
    otherwise ``access_token`` is used to build an authenticated HTTP client.
    """
    if client is None:
        if access_token is None:
            raise ValueError(
                "Either access_token or a pre-configured client is required."
            )
        client = build_mcp_client(
            access_token,
            server_url=server_url,
            timeout=timeout,
        )

    async with MCPAdapter(client) as adapter:
        yield adapter


async def discover_mcp_tools(
    adapter: MCPAdapter,
    *,
    excluded_tools: Collection[str] = BLOCKED_AGENT_TOOLS,
) -> list[BaseTool]:
    """Dynamically discover MCP tools and exclude blocked tools."""
    discovered = await adapter.list_tools()
    excluded = set(excluded_tools)

    tools = [tool for tool in discovered if tool.name not in excluded]

    if not tools:
        raise RuntimeError(
            "No usable MCP tools were discovered from the MCP server."
        )

    return tools
