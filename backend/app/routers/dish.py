
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.schemas import PaginatedResponse
from app.schemas.dish import DishRead

from app.services.dish_service import (
    get_dishes,
    get_dish_by_id,
)


router = APIRouter(
    prefix="/api/dishes",
    tags=["Dishes"]
)


# 4. GET /api/dishes
@router.get(
    "",
    response_model=PaginatedResponse[DishRead]
)
async def list_dishes(
    page: int = Query(1, ge=1),
    per_page: int = Query(10, ge=1, le=100),
    search: str | None = None,
    restaurant_id: str | None = None,
    veg_type: str | None = Query(
        None,
        pattern="^(veg|egg|nonveg)$"
    ),
    jain_friendly: bool | None = None,
    spice_level: int | None = Query(None, ge=0, le=5),
    min_price: float | None = Query(None, ge=0),
    max_price: float | None = Query(None, ge=0),
    min_rating: float | None = Query(None, ge=0, le=5),
    max_prep_minutes: int | None = Query(None, ge=0),
    db: AsyncSession = Depends(get_db),
):
    if (
        min_price is not None
        and max_price is not None
        and min_price > max_price
    ):
        raise HTTPException(
            status_code=400,
            detail="min_price cannot exceed max_price"
        )

    return await get_dishes(
        db=db,
        page=page,
        per_page=per_page,
        search=search,
        restaurant_id=restaurant_id,
        veg_type=veg_type,
        jain_friendly=jain_friendly,
        spice_level=spice_level,
        min_price=min_price,
        max_price=max_price,
        min_rating=min_rating,
        max_prep_minutes=max_prep_minutes,
    )


# 5. GET /api/dishes/{id}
@router.get(
    "/{dish_id}",
    response_model=DishRead
)
async def dish_details(
    dish_id: str,
    db: AsyncSession = Depends(get_db),
):
    dish = await get_dish_by_id(
        db, dish_id
    )

    if dish is None:
        raise HTTPException(
            status_code=404,
            detail="Dish not found"
        )

    return dish
