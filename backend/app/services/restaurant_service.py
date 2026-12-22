
import math

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.restaurant import Restaurant
from app.models.dish import Dish


async def get_restaurants(
    db: AsyncSession,
    page: int = 1,
    per_page: int = 10,
    city: str | None = None,
    cuisine: str | None = None,
    is_open: bool | None = None,
    min_rating: float | None = None,
    max_price_band: int | None = None,
    search: str | None = None,
):
    query = select(Restaurant)

    # Apply filters
    if city:
        query = query.where(
            func.lower(Restaurant.city) == city.lower()
        )

    if cuisine:
        query = query.where(
            func.lower(Restaurant.cuisine).contains(cuisine.lower())
        )

    if is_open is not None:
        query = query.where(Restaurant.is_open == is_open)

    if min_rating is not None:
        query = query.where(
            Restaurant.rating >= min_rating
        )

    if max_price_band is not None:
        query = query.where(
            Restaurant.price_band <= max_price_band
        )

    if search:
        query = query.where(
            Restaurant.name.ilike(f"%{search}%")
        )

    # Get total count before pagination
    count_query = select(func.count()).select_from(
        query.order_by(None).subquery()
    )

    total = await db.scalar(count_query)
    total = total or 0

    # Pagination
    offset = (page - 1) * per_page

    query = (
        query
        .order_by(Restaurant.rating.desc())
        .offset(offset)
        .limit(per_page)
    )

    result = await db.scalars(query)
    restaurants = result.all()

    return {
        "items": restaurants,
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": math.ceil(total / per_page) if total else 0,
    }


async def get_restaurant_by_id(
    db: AsyncSession,
    restaurant_id: str
):
    query = select(Restaurant).where(
        Restaurant.id == restaurant_id
    )

    result = await db.scalar(query)

    return result


async def get_restaurant_menu(
    db: AsyncSession,
    restaurant_id: str,
    page: int = 1,
    per_page: int = 20,
    veg_type: str | None = None,
    jain_friendly: bool | None = None,
):
    # Check whether restaurant exists
    restaurant = await get_restaurant_by_id(
        db, restaurant_id
    )

    if restaurant is None:
        return None

    query = select(Dish).where(
        Dish.restaurant_id == restaurant_id
    )

    if veg_type:
        query = query.where(
            Dish.veg_type == veg_type
        )

    if jain_friendly is not None:
        query = query.where(
            Dish.jain_friendly == jain_friendly
        )

    count_query = select(func.count()).select_from(
        query.order_by(None).subquery()
    )

    total = await db.scalar(count_query)
    total = total or 0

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
