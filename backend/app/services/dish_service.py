
import math

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.dish import Dish
from app.models.restaurant import Restaurant
from app.models.user import UserProfile
from app.utils.order_helper import validate_dish_for_profile


async def get_dishes(
    db: AsyncSession,
    page: int = 1,
    per_page: int = 10,
    search: str | None = None,
    restaurant_id: str | None = None,
    veg_type: str | None = None,
    jain_friendly: bool | None = None,
    spice_level: int | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    min_rating: float | None = None,
    max_prep_minutes: int | None = None,
):
    query = select(Dish)

    # Search by dish name
    if search:
        query = query.where(
            Dish.name.ilike(f"%{search}%")
        )

    # Restaurant filter
    if restaurant_id:
        query = query.where(
            Dish.restaurant_id == restaurant_id
        )

    # Dietary filters
    if veg_type:
        query = query.where(
            Dish.veg_type == veg_type
        )

    if jain_friendly is not None:
        query = query.where(
            Dish.jain_friendly == jain_friendly
        )

    # Spice level
    if spice_level is not None:
        query = query.where(
            Dish.spice_level == spice_level
        )

    # Price range
    if min_price is not None:
        query = query.where(
            Dish.price >= min_price
        )

    if max_price is not None:
        query = query.where(
            Dish.price <= max_price
        )

    # Rating filter
    if min_rating is not None:
        query = query.where(
            Dish.rating >= min_rating
        )

    # Preparation time
    if max_prep_minutes is not None:
        query = query.where(
            Dish.prep_minutes <= max_prep_minutes
        )

    # Total matching dishes
    count_query = select(func.count()).select_from(
        query.order_by(None).subquery()
    )

    total = await db.scalar(count_query)
    total = total or 0

    # Pagination
    offset = (page - 1) * per_page

    query = (
        query
        .order_by(Dish.rating.desc())
        .offset(offset)
        .limit(per_page)
    )

    result = await db.scalars(query)
    dishes = result.all()

    return {
        "items": dishes,
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": math.ceil(total / per_page) if total else 0,
    }


async def get_dish_by_id(
    db: AsyncSession,
    dish_id: str
):
    query = select(Dish).where(
        Dish.id == dish_id
    )

    result = await db.scalar(query)

    return result


async def search_dishes_for_user(
    db: AsyncSession,
    *,
    search: str | None = None,
    city: str | None = None,
    cuisine: str | None = None,
    restaurant_id: str | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    min_spice_level: int | None = None,
    max_spice_level: int | None = None,
    max_prep_minutes: int | None = None,
    is_open: bool | None = True,
    profile: UserProfile | None = None,
    page: int = 1,
    per_page: int = 20,
):
    """Search dishes joined with restaurants, enforcing user diet and allergens."""
    query = (
        select(Dish)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .options(selectinload(Dish.restaurant))
    )

    if search and search.strip():
        query = query.where(Dish.name.ilike(f"%{search.strip()}%"))

    if city and city.strip():
        query = query.where(
            func.lower(Restaurant.city) == city.strip().lower()
        )

    if cuisine and cuisine.strip():
        query = query.where(
            func.lower(Restaurant.cuisine).contains(cuisine.strip().lower())
        )

    if restaurant_id and restaurant_id.strip():
        query = query.where(Dish.restaurant_id == restaurant_id.strip())

    if is_open is not None:
        query = query.where(Restaurant.is_open == is_open)

    if min_price is not None:
        query = query.where(Dish.price >= min_price)

    if max_price is not None:
        query = query.where(Dish.price <= max_price)

    if min_spice_level is not None:
        query = query.where(Dish.spice_level >= min_spice_level)

    if max_spice_level is not None:
        query = query.where(Dish.spice_level <= max_spice_level)

    if max_prep_minutes is not None:
        query = query.where(Dish.prep_minutes <= max_prep_minutes)

    if profile is not None:
        if profile.diet == "veg":
            query = query.where(Dish.veg_type == "veg")
        elif profile.diet == "jain":
            query = query.where(Dish.jain_friendly.is_(True))
        elif profile.diet == "eggetarian":
            query = query.where(Dish.veg_type != "nonveg")

    query = query.order_by(
        Restaurant.is_open.desc(),
        Dish.rating.desc(),
        Restaurant.rating.desc(),
    )

    result = await db.scalars(query)
    candidates = result.all()

    if profile is not None:
        filtered: list[Dish] = []
        for dish in candidates:
            try:
                validate_dish_for_profile(dish, profile)
            except ValueError:
                continue
            filtered.append(dish)
        candidates = filtered

    total = len(candidates)
    offset = (page - 1) * per_page
    items = candidates[offset : offset + per_page]

    return {
        "items": items,
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": math.ceil(total / per_page) if total else 0,
    }
