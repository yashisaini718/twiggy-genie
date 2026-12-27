from app.db.database import AsyncSessionLocal
from app.mcp_server.helper import error_response, get_verified_user_id, serialize
from app.mcp_server.instance import mcp
from app.services.dish_service import search_dishes_for_user
from app.services.user_service import get_user_profile





# =========================================================
# TOOL 12: SEARCH DISHES
# =========================================================

@mcp.tool()
async def search_dishes(
    dish_name: str | None = None,
    city: str | None = None,
    cuisine: str | None = None,
    restaurant_id: str | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    min_spice_level: int | None = None,
    max_spice_level: int | None = None,
    max_prep_minutes: int | None = None,
    is_open: bool | None = True,
    page: int = 1,
    per_page: int = 20,
) -> dict:
    """
    Search dishes across restaurants by dish name, city, cuisine,
    restaurant ID, price range, spice level (0-5), and prep time.

    Leave dish_name as None when searching by diet, cuisine, spice level,
    or meal occasion (such as lunch or dinner).
    For "spicy" requests, use min_spice_level=3 (spice_level > 2).
    For "light" or "mild" requests, use max_spice_level=2.

    Automatically enforces the authenticated user's saved dietary
    preferences and allergen restrictions.
    """
    if page < 1:
        return error_response(ValueError("Page must be at least 1."))

    if not 1 <= per_page <= 50:
        return error_response(
            ValueError("per_page must be between 1 and 50.")
        )

    if min_price is not None and min_price < 0:
        return error_response(ValueError("min_price cannot be negative."))

    if max_price is not None and max_price < 0:
        return error_response(ValueError("max_price cannot be negative."))

    if (
        min_price is not None
        and max_price is not None
        and min_price > max_price
    ):
        return error_response(
            ValueError("min_price cannot exceed max_price.")
        )

    if min_spice_level is not None and not 0 <= min_spice_level <= 5:
        return error_response(
            ValueError("min_spice_level must be between 0 and 5.")
        )

    if max_spice_level is not None and not 0 <= max_spice_level <= 5:
        return error_response(
            ValueError("max_spice_level must be between 0 and 5.")
        )

    if (
        min_spice_level is not None
        and max_spice_level is not None
        and min_spice_level > max_spice_level
    ):
        return error_response(
            ValueError("min_spice_level cannot exceed max_spice_level.")
        )

    if max_prep_minutes is not None and max_prep_minutes < 0:
        return error_response(
            ValueError("max_prep_minutes cannot be negative.")
        )

    try:
        async with AsyncSessionLocal() as db:
            user_id = await get_verified_user_id(db)
            profile = await get_user_profile(user_id, db)

            result = await search_dishes_for_user(
                db=db,
                search=dish_name,
                city=city,
                cuisine=cuisine,
                restaurant_id=restaurant_id,
                min_price=min_price,
                max_price=max_price,
                min_spice_level=min_spice_level,
                max_spice_level=max_spice_level,
                max_prep_minutes=max_prep_minutes,
                is_open=is_open,
                profile=profile,
                page=page,
                per_page=per_page,
            )

            dishes = []
            for dish in result["items"]:
                restaurant = dish.restaurant
                dishes.append({
                    "id": dish.id,
                    "name": dish.name,
                    "veg_type": dish.veg_type,
                    "jain_friendly": dish.jain_friendly,
                    "spice_level": dish.spice_level,
                    "allergens": dish.allergens,
                    "price": dish.price,
                    "prep_minutes": dish.prep_minutes,
                    "rating": dish.rating,
                    "restaurant": {
                        "id": restaurant.id,
                        "name": restaurant.name,
                        "city": restaurant.city,
                        "rating": restaurant.rating,
                        "is_open": restaurant.is_open,
                    },
                })

            return serialize({
                "success": True,
                "dishes": dishes,
                "pagination": {
                    "page": result["page"],
                    "per_page": result["per_page"],
                    "total": result["total"],
                    "total_pages": result["total_pages"],
                },
            })

    except (ValueError, PermissionError) as exc:
        return error_response(exc)
