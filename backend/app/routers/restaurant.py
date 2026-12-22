
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.schemas import PaginatedResponse
from app.schemas.restaurant import RestaurantRead
from app.schemas.dish import DishRead

from app.services.restaurant_service import (
    get_restaurants,
    get_restaurant_by_id,
    get_restaurant_menu,
)


router = APIRouter(
    prefix="/api/restaurants",
    tags=["Restaurants"]
)


# 1. GET /api/restaurants
@router.get(
    "",
    response_model=PaginatedResponse[RestaurantRead]
)
async def list_restaurants(
    page: int = Query(1, ge=1),
    per_page: int = Query(10, ge=1, le=100),
    city: str | None = None,
    cuisine: str | None = None,
    is_open: bool | None = None,
    min_rating: float | None = Query(None, ge=0, le=5),
    max_price_band: int | None = Query(None, ge=1, le=4),
    search: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    return await get_restaurants(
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


# 2. GET /api/restaurants/{id}
@router.get(
    "/{restaurant_id}",
    response_model=RestaurantRead
)
async def restaurant_details(
    restaurant_id: str,
    db: AsyncSession = Depends(get_db),
):
    restaurant = await get_restaurant_by_id(
        db, restaurant_id
    )

    if restaurant is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    return restaurant


# 3. GET /api/restaurants/{id}/menu
@router.get(
    "/{restaurant_id}/menu",
    response_model=PaginatedResponse[DishRead]
)
async def restaurant_menu(
    restaurant_id: str,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    veg_type: str | None = Query(
        None,
        pattern="^(veg|egg|nonveg)$"
    ),
    jain_friendly: bool | None = None,
    db: AsyncSession = Depends(get_db),
):
    menu = await get_restaurant_menu(
        db=db,
        restaurant_id=restaurant_id,
        page=page,
        per_page=per_page,
        veg_type=veg_type,
        jain_friendly=jain_friendly,
    )

    if menu is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    return menu
