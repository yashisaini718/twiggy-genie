from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select

from app.models.user import User

from app.mcp_server.auth import get_authenticated_user_id


# ---------------------------------------------------------
# COMMON HELPERS
# ---------------------------------------------------------

def serialize(value: Any) -> Any:
    """
    Convert values that are not JSON-native into
    JSON-serializable values.
    """

    if isinstance(value, Decimal):
        return str(value)

    if isinstance(value, datetime):
        return value.isoformat()

    if isinstance(value, dict):
        return {
            key: serialize(item)
            for key, item in value.items()
        }

    if isinstance(value, list):
        return [serialize(item) for item in value]

    return value


async def get_verified_user_id(db):
    """
    Obtain the user ID from the authenticated MCP request
    and verify that the user still exists in the database.

    Never accept user_id from an AI tool argument.
    """

    user_id = get_authenticated_user_id()

    result = await db.scalar(
        select(User.id).where(User.id == user_id)
    )

    if result is None:
        raise PermissionError("Authenticated user no longer exists.")

    return user_id


def error_response(exc: Exception) -> dict[str, Any]:
    return {
        "success": False,
        "error": str(exc),
    }