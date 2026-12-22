
import math

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.dish import Dish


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
