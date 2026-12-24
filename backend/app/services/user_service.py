from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User, UserProfile
from app.schemas.user import UserProfileRequest


async def get_user_profile(
    user_id: int,
    db: AsyncSession
):
    result = await db.execute(
        select(UserProfile).where(
            UserProfile.user_id == user_id
        )
    )

    return result.scalar_one_or_none()


# implemented an upsert operation: if the profile exists, update it; otherwise, create it.
async def create_or_update_profile(
    user: User,
    profile_data: UserProfileRequest,
    db: AsyncSession
):
    profile = await get_user_profile(user.id, db)

    profile_values = profile_data.model_dump()

    if profile is None:

        profile = UserProfile(
            user_id=user.id,
            **profile_values
        )

        db.add(profile)

    else:

        for field, value in profile_values.items():
            setattr(profile, field, value)

    await db.commit()
    await db.refresh(profile)

    return profile



async def delete_user_profile(
    user_id: int,
    db: AsyncSession
):
    profile = await get_user_profile(user_id, db)

    if profile is None:
        return False

    await db.delete(profile)
    await db.commit()

    return True