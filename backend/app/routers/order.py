from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.schemas.order import OrderPreviewResponse
from app.services.order_service import preview_order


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