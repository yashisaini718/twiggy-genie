from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.models.user import User
from app.schemas.user import (
    UserProfileRequest,
    UserProfileResponse
)
from app.services.user_service import (
    get_user_profile,
    create_or_update_profile,
    delete_user_profile
)
from app.core.dependencies import get_current_user


router = APIRouter(
    prefix="/api/users",
    tags=["User Profile"]
)


@router.get(
    "/me/profile",
    response_model=UserProfileResponse
)
async def read_profile(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):

    profile = await get_user_profile(
        current_user.id,
        db
    )

    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found. Please create your profile."
        )

    return profile


@router.put(
    "/me/profile",
    response_model=UserProfileResponse
)
async def save_profile(
    profile_data: UserProfileRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):

    profile = await create_or_update_profile(
        current_user.id,
        profile_data,
        db
    )

    return profile


@router.delete("/me/profile")
async def remove_profile(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):

    deleted = await delete_user_profile(
        current_user.id,
        db
    )

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found"
        )

    return {"message": "Profile deleted successfully"}