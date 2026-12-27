
from app.db.database import AsyncSessionLocal

from app.services.restaurant_service import (
    get_restaurants,
    get_restaurant_by_id,
    get_restaurant_menu,
)

from app.mcp_server.instance import mcp

from app.mcp_server.helper import serialize, get_verified_user_id, error_response


# =========================================================
# TOOL 1: SEARCH RESTAURANTS
# =========================================================

@mcp.tool()
async def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    is_open: bool | None = True,
    min_rating: float | None = None,
    max_price_band: int | None = None,
    search: str | None = None,
    page: int = 1,
    per_page: int = 10,
) -> dict:
    """
    Search restaurants by city, cuisine, availability,
    rating, price band, or restaurant name.

    Price bands range from 1 (lowest) to 4 (highest).
    """

    if page < 1:
        return error_response(ValueError("Page must be at least 1."))

    if not 1 <= per_page <= 50:
        return error_response(
            ValueError("per_page must be between 1 and 50.")
        )

    if min_rating is not None and not 0 <= min_rating <= 5:
        return error_response(
            ValueError("min_rating must be between 0 and 5.")
        )

    if max_price_band is not None and not 1 <= max_price_band <= 4:
        return error_response(
            ValueError("max_price_band must be between 1 and 4.")
        )

    try:
        async with AsyncSessionLocal() as db:

            await get_verified_user_id(db)

            result = await get_restaurants(
                db=db,
                page=page,
                per_page=per_page,
                city=city,
                cuisine=cuisine,
                is_open=is_open,
                min_rating=min_rating,
                max_price_band=max_price_band,
                search=search,
            )

            restaurants = []

            for restaurant in result["items"]:
                restaurants.append({
                    "id": restaurant.id,
                    "name": restaurant.name,
                    "city": restaurant.city,
                    "cuisine": restaurant.cuisine,
                    "rating": restaurant.rating,
                    "is_open": restaurant.is_open,
                    "open_hours": restaurant.open_hours,
                    "price_band": restaurant.price_band,
                })

            return {
                "success": True,
                "restaurants": restaurants,
                "pagination": {
                    "page": result["page"],
                    "per_page": result["per_page"],
                    "total": result["total"],
                    "total_pages": result["total_pages"],
                },
            }

    except (ValueError, PermissionError) as exc:
        return error_response(exc)


# =========================================================
# TOOL 2: GET RESTAURANT MENU
# =========================================================

@mcp.tool()
async def get_menu(
    restaurant_id: str,
    page: int = 1,
    per_page: int = 20,
    veg_type: str | None = None,
    jain_friendly: bool | None = None,
) -> dict:
    """
    Get the menu of a restaurant.

    Optionally filter by veg_type (veg, egg, nonveg)
    or Jain friendliness.
    """

    if not restaurant_id.strip():
        return error_response(
            ValueError("restaurant_id is required.")
        )

    if page < 1 or not 1 <= per_page <= 50:
        return error_response(
            ValueError("Invalid pagination values.")
        )

    if veg_type is not None and veg_type not in {
        "veg", "egg", "nonveg"
    }:
        return error_response(
            ValueError("veg_type must be veg, egg, or nonveg.")
        )

    try:
        async with AsyncSessionLocal() as db:

            await get_verified_user_id(db)

            restaurant = await get_restaurant_by_id(
                db=db,
                restaurant_id=restaurant_id,
            )

            if restaurant is None:
                return error_response(
                    ValueError("Restaurant not found.")
                )

            result = await get_restaurant_menu(
                db=db,
                restaurant_id=restaurant_id,
                page=page,
                per_page=per_page,
                veg_type=veg_type,
                jain_friendly=jain_friendly,
            )
            if result is None:
                return error_response(
                    ValueError("Restaurant menu not found.")
                )


            dishes = []

            for dish in result["items"]:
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
                })

            return serialize({
                "success": True,
                "restaurant": {
                    "id": restaurant.id,
                    "name": restaurant.name,
                    "city": restaurant.city,
                    "is_open": restaurant.is_open,
                },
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
