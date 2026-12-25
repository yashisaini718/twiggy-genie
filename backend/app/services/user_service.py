from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User, UserProfile
from app.schemas.user import UserProfileRequest
from app.services.geocoding_routing_service import (
    geocode_address,
    GeocodingError,
)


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
async def create_or_update_profile(user_id: int, profile_data, db):

    updates = profile_data.model_dump(exclude_unset=True)

    profile = await get_user_profile(user_id, db)

    # Determine the address and city to geocode.
    address = updates.get(
        "address",
        profile.address if profile else None
    )

    city = updates.get(
        "city",
        profile.city if profile else None
    )

    address_changed = (
        "address" in updates
        or (profile is not None and "city" in updates and address)
    )

    # Geocode when a non-empty address is available.
    if address and address.strip() and address_changed:

        if not city:
            raise ValueError("City is required for geocoding.")

        try:
            coordinates = await geocode_address(
                f"{address.strip()}, {city}, India"
            )

        except GeocodingError as exc:
            print("Original geocoding error:", repr(exc))

            raise ValueError(
                f"Geocoding failed: {exc}"
            ) from exc
            # raise ValueError(
            #     "Could not locate this delivery address. "
            #     "Please check the address and try again."
            # ) from exc

        updates["address"] = address.strip()
        updates["latitude"] = coordinates.latitude
        updates["longitude"] = coordinates.longitude

    elif "address" in updates:
        # Explicitly clearing the address.
        updates["address"] = None
        updates["latitude"] = None
        updates["longitude"] = None

    if profile:
        # Update existing profile.
        for field, value in updates.items():
            setattr(profile, field, value)

    else:
        # Create new profile.
        profile = UserProfile(
            user_id=user_id,
            **updates
        )
        db.add(profile)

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