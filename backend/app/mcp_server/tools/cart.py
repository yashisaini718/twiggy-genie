
from app.db.database import AsyncSessionLocal

from app.services.cart_service import (
    add_item_to_cart,
    get_user_cart,
    clear_user_cart
)

from app.mcp_server.instance import mcp

from app.mcp_server.helper import serialize, get_verified_user_id, error_response


# =========================================================
# TOOL 3: ADD ITEM TO CART
# =========================================================

@mcp.tool()
async def add_to_cart(
    dish_id: str,
    quantity: int = 1,
) -> dict:
    """
    Add a dish to the authenticated user's cart.

    A cart can contain dishes from only one restaurant.
    Quantity must be between 1 and 50.
    """

    if not dish_id.strip():
        return error_response(
            ValueError("dish_id is required.")
        )

    if not 1 <= quantity <= 50:
        return error_response(
            ValueError("Quantity must be between 1 and 50.")
        )

    try:
        async with AsyncSessionLocal() as db:

            user_id = await get_verified_user_id(db)

            cart = await add_item_to_cart(
                user_id=user_id,
                dish_id=dish_id,
                quantity=quantity,
                db=db,
            )

            return serialize({
                "success": True,
                "message": "Item added to cart.",
                "cart": cart,
            })

    except (ValueError, PermissionError) as exc:
        return error_response(exc)


# =========================================================
# TOOL 4: VIEW CART
# =========================================================

@mcp.tool()
async def view_cart() -> dict:
    """
    View the authenticated user's current active cart,
    including dishes, quantities, and subtotal.
    """

    try:
        async with AsyncSessionLocal() as db:

            user_id = await get_verified_user_id(db)

            cart = await get_user_cart(
                user_id=user_id,
                db=db,
            )

            return serialize({
                "success": True,
                "cart": cart,
            })

    except (ValueError, PermissionError) as exc:
        return error_response(exc)

# =========================================================
# TOOL 5: ADD ITEM TO CART
# =========================================================

@mcp.tool()
async def clear_cart() -> dict:
    """Remove all items from the authenticated user's active cart."""

    async with AsyncSessionLocal() as db:
        user_id = await get_verified_user_id(db)

        try:
            await clear_user_cart(user_id, db)

            return {
                "success": True,
                "message": "Cart cleared successfully."
            }

        except ValueError as exc:
            return {
                "success": False,
                "error": str(exc)
            }