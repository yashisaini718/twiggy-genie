
from app.db.database import AsyncSessionLocal

from app.services.order_service.preview_order_service import (
    preview_order as preview_order_service,
)

from app.services.order_service.place_order_service import (
    place_order as place_order_service,
)

from app.services.order_service.order_tracking_service import (
    track_order as track_order_service,
    cancel_order as cancel_order_service,
)
from app.mcp_server.instance import mcp

from app.mcp_server.helper import serialize, get_verified_user_id, error_response


# =========================================================
# TOOL 6: PREVIEW ORDER
# =========================================================

@mcp.tool()
async def preview_order() -> dict:
    """
    Preview the authenticated user's cart before ordering.

    Validates delivery address, dietary preferences,
    allergens, budget, restaurant availability and delivery.

    Returns a confirmation_id required to place the order.
    The confirmation expires after five minutes.
    """

    try:
        async with AsyncSessionLocal() as db:

            user_id = await get_verified_user_id(db)

            preview = await preview_order_service(
                user_id=user_id,
                db=db,
            )

            return serialize({
                "success": True,
                "message": (
                    "Order preview created. "
                    "Ask the user to review and explicitly approve "
                    "before placing the order."
                ),
                "preview": preview,
            })

    except (ValueError, PermissionError) as exc:
        return error_response(exc)


# =========================================================
# TOOL 7: PLACE ORDER
# =========================================================

@mcp.tool()
async def place_order(
    confirmation_id: str,
    approved: bool = False,
) -> dict:
    """
    Place an order using a valid order preview confirmation ID.

    approved must be true only after the user has explicitly
    approved the exact order summary.

    The confirmation must belong to the authenticated user,
    must not have expired, and must not have been used before.
    """

    if approved is not True:
        return error_response(
            ValueError(
                "Explicit user approval is required before placing "
                "an order. Show the order summary and ask the user."
            )
        )

    if not confirmation_id.strip():
        return error_response(
            ValueError("confirmation_id is required.")
        )

    try:
        async with AsyncSessionLocal() as db:

            user_id = await get_verified_user_id(db)

            order = await place_order_service(
                user_id=user_id,
                confirmation_id=confirmation_id,
                db=db,
            )

            return serialize({
                "success": True,
                "message": "Your order has been placed successfully.",
                "order": order,
            })

    except (ValueError, PermissionError) as exc:
        return error_response(exc)


# =========================================================
# TOOL 8: TRACK ORDER
# =========================================================

@mcp.tool()
async def track_order(
    order_id: int,
) -> dict:
    """
    Track an order belonging to the authenticated user.

    Returns current order status, restaurant, items,
    amounts, delivery address and timestamps.
    """

    if order_id <= 0:
        return error_response(
            ValueError("Invalid order ID.")
        )

    try:
        async with AsyncSessionLocal() as db:

            user_id = await get_verified_user_id(db)

            order = await track_order_service(
                user_id=user_id,
                order_id=order_id,
                db=db,
            )

            return serialize({
                "success": True,
                "order": order,
            })

    except (ValueError, PermissionError) as exc:
        return error_response(exc)


# =========================================================
# TOOL 9: CANCEL ORDER
# =========================================================

@mcp.tool()
async def cancel_order(
    order_id: int,
) -> dict:
    """
    Cancel an order belonging to the authenticated user.

    Cancellation is only allowed while the order is
    PLACED or ACCEPTED. Orders already being prepared
    cannot be cancelled.
    """

    if order_id <= 0:
        return error_response(
            ValueError("Invalid order ID.")
        )

    try:
        async with AsyncSessionLocal() as db:

            user_id = await get_verified_user_id(db)

            result = await cancel_order_service(
                user_id=user_id,
                order_id=order_id,
                db=db,
            )

            return serialize({
                "success": True,
                "result": result,
            })

    except (ValueError, PermissionError) as exc:
        return error_response(exc)