from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.core.dependencies import get_current_user

from fastapi import HTTPException

from app.models.user import User

from app.schemas.cart import (
    CartResponse, 
    AddCartItemRequest, 
    UpdateCartItemRequest
)

from app.services.cart_service import (
    get_user_cart, 
    add_item_to_cart, 
    update_cart_item, 
    remove_cart_item, 
    clear_user_cart
)


router = APIRouter(
    prefix="/api/cart",
    tags=["Cart"]
)


@router.get("", response_model=CartResponse)
async def view_cart(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):

    cart = await get_user_cart(current_user.id, db)

    return cart

@router.post("/items", response_model=CartResponse, status_code=200)
async def add_cart_item(
    item_data: AddCartItemRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    try:
        cart = await add_item_to_cart(
            user_id=current_user.id,
            dish_id=item_data.dish_id,
            quantity=item_data.quantity,
            db=db
        )

        return cart

    except ValueError as e:
        await db.rollback()
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )
    
@router.patch("/items/{item_id}", response_model=CartResponse)
async def update_cart_item_endpoint(
    item_id: int,
    item_data: UpdateCartItemRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    try:
        return await update_cart_item(
            user_id=current_user.id,
            item_id=item_id,
            quantity=item_data.quantity,
            db=db
        )

    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=404, detail=str(e))
    

@router.delete("/items/{item_id}", response_model=CartResponse)
async def delete_cart_item_endpoint(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    try:
        return await remove_cart_item(
            user_id=current_user.id,
            item_id=item_id,
            db=db
        )

    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=404, detail=str(e))
    


@router.delete("", response_model=CartResponse)
async def clear_cart(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    try:
        return await clear_user_cart(
            user_id=current_user.id,
            db=db
        )

    except ValueError as e:
        await db.rollback()
        raise HTTPException(
            status_code=404,
            detail=str(e)
        )