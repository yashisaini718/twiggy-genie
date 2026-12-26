from contextvars import ContextVar

from starlette.types import ASGIApp, Scope, Receive, Send
from starlette.responses import JSONResponse

from app.core.security import decode_access_token


# Each request/task gets its own authenticated user context.
_current_user_id: ContextVar[int | None] = ContextVar(
    "current_user_id",
    default=None,
)


def get_authenticated_user_id() -> int:
    """
    Return the user ID established by MCP authentication.

    MCP tools must call this instead of accepting user_id
    as an argument from the AI model.
    """
    user_id = _current_user_id.get()

    if user_id is None:
        raise PermissionError("Authentication required.")

    return user_id


class MCPAuthMiddleware:

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ):

        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")

        # Only protect MCP endpoints.
        if path not in {"/mcp", "/mcp/"}:
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        authorization = headers.get(b"authorization")

        if not authorization:
            response = JSONResponse(
                status_code=401,
                content={"detail": "Missing bearer token."},
            )
            await response(scope, receive, send)
            return

        try:
            scheme, token = authorization.decode().split(" ", 1)

            if scheme.lower() != "bearer" or not token:
                raise ValueError("Invalid authorization header.")

            payload = decode_access_token(token)

            user_id = int(payload["sub"])

            if user_id <= 0:
                raise ValueError("Invalid user ID.")

        except Exception:
            response = JSONResponse(
                status_code=401,
                content={"detail": "Invalid or expired access token."},
            )
            await response(scope, receive, send)
            return

        # Set the authenticated user for this request.
        context_token = _current_user_id.set(user_id)

        try:
            await self.app(scope, receive, send)
        finally:
            # Prevent identity leaking into another request/task.
            _current_user_id.reset(context_token)