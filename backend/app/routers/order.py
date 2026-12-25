from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.schemas.order import (
    OrderPreviewResponse, 
    PlaceOrderRequest, 
    PlaceOrderResponse,
    OrderTrackingResponse, 
    OrderCancellationResponse,
    OrderStatusUpdateResponse
)

from backend.app.services.order_service.preview_order_service import preview_order
from backend.app.services.order_service.place_order_service import place_order
from app.services.order_service.order_tracking_service import (
    track_order,
    cancel_order,
)
from app.services.order_service.order_status_service import advance_order_status

router = APIRouter(
    prefix="/api/orders",
    tags=["Orders"]
)


@router.post(
    "/preview",
    response_model=OrderPreviewResponse
)
async def create_order_preview(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    try:
        return await preview_order(
            user_id=current_user.id,
            db=db
        )

    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )
    

@router.post(
    "/place",
    response_model=PlaceOrderResponse
)
async def create_order(
    request: PlaceOrderRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    if not request.approved:
        raise HTTPException(
            status_code=400,
            detail="Explicit approval is required to place an order."
        )

    try:
        return await place_order(
            user_id=current_user.id,
            confirmation_id=request.confirmation_id,
            db=db
        )

    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )
    

@router.get(
    "/{order_id}",
    response_model=OrderTrackingResponse
)
async def get_order_status(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    try:
        return await track_order(
            user_id=current_user.id,
            order_id=order_id,
            db=db
        )

    except ValueError as e:
        raise HTTPException(
            status_code=404,
            detail=str(e)
        )


@router.post(
    "/{order_id}/cancel",
    response_model=OrderCancellationResponse
)
async def cancel_user_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    try:
        return await cancel_order(
            user_id=current_user.id,
            order_id=order_id,
            db=db
        )

    except ValueError as e:
        message = str(e)

        status_code = 404 if message == "Order not found." else 400

        raise HTTPException(
            status_code=status_code,
            detail=message
        )
    

@router.post(
    "/{order_id}/simulate-next",
    response_model=OrderStatusUpdateResponse
)
async def simulate_next_order_status(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    try:
        return await advance_order_status(
            user_id=current_user.id,
            order_id=order_id,
            db=db
        )

    except ValueError as e:
        message = str(e)
        status_code = 404 if message == "Order not found." else 400

        raise HTTPException(
            status_code=status_code,
            detail=message
        )