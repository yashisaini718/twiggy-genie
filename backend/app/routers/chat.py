import logging

import groq
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials

from app.agent.chat_service import (
    format_sse_event,
    resolve_user_conversation,
    run_chat_turn,
    stream_chat_turn,
)
from app.core.dependencies import bearer_scheme, get_current_user
from app.models.user import User
from app.schemas.chat import ChatRequest, ChatResponse

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/chat",
    tags=["Chat"],
)


def _map_chat_error(exc: Exception) -> HTTPException:
    if isinstance(exc, PermissionError):
        return HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        )
    if isinstance(exc, ValueError):
        return HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    if isinstance(exc, groq.RateLimitError):
        logger.warning("Groq rate limit reached: %s", type(exc).__name__)
        return HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="The AI assistant is temporarily rate-limited. Please try again in a moment.",
        )
    if isinstance(exc, groq.APITimeoutError):
        logger.warning("Groq request timed out.")
        return HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="The AI assistant timed out. Please try again.",
        )
    if isinstance(exc, groq.APIError):
        logger.warning("Groq API error: %s", type(exc).__name__)
        return HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The AI service encountered an error. Please try again.",
        )
    return HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail=str(exc),
    )


@router.post("", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
):
    try:
        result = await run_chat_turn(
            user_id=current_user.id,
            access_token=credentials.credentials,
            message=request.message,
            conversation_id=request.conversation_id,
        )
    except (
        PermissionError,
        ValueError,
        RuntimeError,
        groq.RateLimitError,
        groq.APITimeoutError,
        groq.APIError,
    ) as exc:
        raise _map_chat_error(exc) from exc

    return ChatResponse(
        conversation_id=result.conversation_id,
        reply=result.reply,
        pending_confirmation=result.pending_confirmation,
    )


@router.post("/stream")
async def chat_stream(
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
):
    # Enforce conversation ownership before starting the SSE response so
    # unauthorized requests receive HTTP 403 directly.
    try:
        conversation_id, thread_id = await resolve_user_conversation(
            user_id=current_user.id,
            conversation_id=request.conversation_id,
        )
    except (PermissionError, ValueError) as exc:
        raise _map_chat_error(exc) from exc

    async def event_generator():
        try:
            async for item in stream_chat_turn(
                user_id=current_user.id,
                access_token=credentials.credentials,
                message=request.message,
                conversation_id=conversation_id,
                thread_id=thread_id,
            ):
                yield format_sse_event(item["event"], item["data"])
        except (
            PermissionError,
            ValueError,
            RuntimeError,
            groq.RateLimitError,
            groq.APITimeoutError,
            groq.APIError,
        ) as exc:
            http_exc = _map_chat_error(exc)
            yield format_sse_event(
                "error",
                {"status_code": http_exc.status_code, "detail": http_exc.detail},
            )

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
