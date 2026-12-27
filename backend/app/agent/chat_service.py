import json
import logging
import time
from collections.abc import AsyncGenerator, Sequence
from dataclasses import dataclass
from typing import Any

from fastmcp.client import Client
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import BaseMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.base import BaseCheckpointSaver

from app.agent.graph import genie_agent_session
from app.agent.persistence import get_active_conversation_store
from app.agent.state import ConversationStore
from app.config import settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ChatTurnResult:
    """Normalized result of one conversational turn."""

    conversation_id: str
    reply: str
    pending_confirmation: dict[str, Any] | None = None


def extract_message_text(content: Any) -> str:
    """Extract plain text from a LangChain message content field."""
    if isinstance(content, str):
        return content

    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                text = block.get("text")
                if isinstance(text, str):
                    parts.append(text)
        return "\n".join(parts)

    return str(content)


def _extract_stream_chunk_text(content: Any) -> str:
    """Extract text delta from a streaming chunk without inserting newlines."""
    if isinstance(content, str):
        return content

    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                text = block.get("text")
                if isinstance(text, str):
                    parts.append(text)
        return "".join(parts)

    return ""


def _parse_json_object(content: Any) -> dict[str, Any] | None:
    text = extract_message_text(content).strip()
    if not text:
        return None
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _preview_from_tool_content(content: Any) -> dict[str, Any] | None:
    payload = _parse_json_object(content)
    if not payload or payload.get("success") is not True:
        return None
    preview = payload.get("preview")
    if isinstance(preview, dict) and preview.get("confirmation_id"):
        return preview
    return None


def _extract_current_turn_tool_names(messages: Sequence[BaseMessage]) -> list[str]:
    last_human_idx = -1
    for idx, msg in enumerate(messages):
        if isinstance(msg, HumanMessage):
            last_human_idx = idx
    current_turn = messages[last_human_idx + 1 :] if last_human_idx >= 0 else messages
    return [
        msg.name
        for msg in current_turn
        if isinstance(msg, ToolMessage) and msg.name
    ]


def extract_pending_confirmation(
    messages: Sequence[BaseMessage],
) -> dict[str, Any] | None:
    """Extract a backend-issued order preview from the current turn only.

    Only inspects ``ToolMessage`` objects emitted after the last
    ``HumanMessage`` so stale previews from earlier turns are never replayed.
    """
    last_human_idx = -1
    for idx, msg in enumerate(messages):
        if isinstance(msg, HumanMessage):
            last_human_idx = idx

    current_turn = messages[last_human_idx + 1 :] if last_human_idx >= 0 else messages

    pending: dict[str, Any] | None = None
    for msg in current_turn:
        if not isinstance(msg, ToolMessage) or msg.name != "preview_order":
            continue
        candidate = _preview_from_tool_content(msg.content)
        if candidate is not None:
            pending = candidate

    return pending


def format_sse_event(event: str, data: dict[str, Any]) -> str:
    """Format a Server-Sent Events frame."""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def resolve_user_conversation(
    *,
    user_id: int,
    conversation_id: str | None = None,
    conversation_store: ConversationStore | None = None,
) -> tuple[str, str]:
    store = (
        conversation_store
        if conversation_store is not None
        else get_active_conversation_store()
    )
    return await store.aresolve_thread_id(
        user_id=user_id,
        conversation_id=conversation_id,
    )


async def run_chat_turn(
    *,
    user_id: int,
    access_token: str,
    message: str,
    conversation_id: str | None = None,
    conversation_store: ConversationStore | None = None,
    server_url: str | None = None,
    client: Client[Any] | None = None,
    model: BaseChatModel | None = None,
    checkpointer: BaseCheckpointSaver[Any] | None = None,
) -> ChatTurnResult:
    """Run one authenticated chat turn through the Genie LangGraph agent."""
    cleaned_message = message.strip()
    if not cleaned_message:
        raise ValueError("Message cannot be empty.")

    resolved_conversation_id, thread_id = await resolve_user_conversation(
        user_id=user_id,
        conversation_id=conversation_id,
        conversation_store=conversation_store,
    )

    started = time.perf_counter()
    async with genie_agent_session(
        access_token=access_token,
        server_url=server_url,
        client=client,
        model=model,
        checkpointer=checkpointer,
    ) as session:
        result = await session.agent.ainvoke(
            {"messages": [{"role": "user", "content": cleaned_message}]},
            config={"configurable": {"thread_id": thread_id}},
        )

    messages: list[BaseMessage] = list(result.get("messages", []))
    reply = extract_message_text(messages[-1].content) if messages else ""
    pending_confirmation = extract_pending_confirmation(messages)
    tools_used = _extract_current_turn_tool_names(messages)
    elapsed_ms = (time.perf_counter() - started) * 1000

    logger.info(
        "chat_turn completed user_id=%s conversation_id=%s model=%s tools=%s latency_ms=%.1f",
        user_id,
        resolved_conversation_id,
        settings.GROQ_MODEL,
        tools_used,
        elapsed_ms,
    )

    return ChatTurnResult(
        conversation_id=resolved_conversation_id,
        reply=reply,
        pending_confirmation=pending_confirmation,
    )


async def stream_chat_turn(
    *,
    user_id: int,
    access_token: str,
    message: str,
    conversation_id: str,
    thread_id: str,
    server_url: str | None = None,
    client: Client[Any] | None = None,
    model: BaseChatModel | None = None,
    checkpointer: BaseCheckpointSaver[Any] | None = None,
) -> AsyncGenerator[dict[str, Any], None]:
    """Stream structured events for one already-authorized chat turn."""
    started = time.perf_counter()
    reply_parts: list[str] = []
    tools_used: list[str] = []
    pending_confirmation: dict[str, Any] | None = None

    yield {"event": "meta", "data": {"conversation_id": conversation_id}}

    async with genie_agent_session(
        access_token=access_token,
        server_url=server_url,
        client=client,
        model=model,
        checkpointer=checkpointer,
    ) as session:
        async for ev in session.agent.astream_events(
            {"messages": [{"role": "user", "content": message}]},
            config={"configurable": {"thread_id": thread_id}},
            version="v2",
        ):
            kind = ev.get("event")
            if kind == "on_chat_model_stream":
                chunk = ev.get("data", {}).get("chunk")
                if chunk is not None:
                    text = _extract_stream_chunk_text(getattr(chunk, "content", ""))
                    if text:
                        reply_parts.append(text)
                        yield {"event": "token", "data": {"text": text}}
            elif kind == "on_tool_start":
                tool_name = ev.get("name") or ""
                if tool_name:
                    tools_used.append(tool_name)
                    yield {"event": "tool_start", "data": {"tool": tool_name}}
            elif kind == "on_tool_end":
                tool_name = ev.get("name") or ""
                output = ev.get("data", {}).get("output")
                if tool_name == "preview_order" and output is not None:
                    raw_content = getattr(output, "content", output)
                    candidate = _preview_from_tool_content(raw_content)
                    if candidate is not None:
                        pending_confirmation = candidate
                if tool_name:
                    yield {"event": "tool_end", "data": {"tool": tool_name}}

    reply = "".join(reply_parts)
    elapsed_ms = (time.perf_counter() - started) * 1000
    logger.info(
        "chat_stream completed user_id=%s conversation_id=%s model=%s tools=%s latency_ms=%.1f",
        user_id,
        conversation_id,
        settings.GROQ_MODEL,
        tools_used,
        elapsed_ms,
    )

    yield {
        "event": "done",
        "data": {
            "conversation_id": conversation_id,
            "reply": reply,
            "pending_confirmation": pending_confirmation,
        },
    }
