
from sqlalchemy import select

from app.db.database import AsyncSessionLocal
from app.models.user import User
from app.schemas.user import UserProfileRequest
from app.services.user_service import (
    get_user_profile,
    create_or_update_profile,
)
from app.mcp_server.auth import get_authenticated_user_id
from app.mcp_server.instance import mcp


async def get_verified_user_id(db):
    """Get the authenticated user and verify that they still exist."""

    user_id = get_authenticated_user_id()

    result = await db.execute(
        select(User.id).where(User.id == user_id)
    )

    verified_id = result.scalar_one_or_none()

    if verified_id is None:
        raise PermissionError("Authenticated user no longer exists.")

    return verified_id


# =========================================================
# TOOL 10: GET PROFILE
# =========================================================

@mcp.tool()
async def get_my_profile() -> dict:
    """
    Retrieve the profile of the currently authenticated user.

    Returns dietary preference, allergens, city, delivery address
    and default budget.
    """

    async with AsyncSessionLocal() as db:
        try:
            user_id = await get_verified_user_id(db)

            profile = await get_user_profile(user_id, db)

            if profile is None:
                return {
                    "success": True,
                    "profile_exists": False,
                    "message": (
                        "Profile not found. Please create your profile "
                        "using update_my_profile."
                    ),
                }

            return {
                "success": True,
                "profile_exists": True,
                "profile": {
                    "city": profile.city,
                    "diet": profile.diet,
                    "allergens": profile.allergens,
                    "default_budget": profile.default_budget,
                    "address": profile.address,
                    "latitude": profile.latitude,
                    "longitude": profile.longitude,
                },
            }

        except (PermissionError, ValueError) as exc:
            return {"success": False, "error": str(exc)}


# =========================================================
# TOOL 11: UPDATE PROFILE
# =========================================================

@mcp.tool()
async def update_my_profile(
    city: str,
    diet: str,
    default_budget: int,
    allergens: list[str] | None = None,
    address: str | None = None,
) -> dict:
    """
    Create or update the authenticated user's profile.

    Supply the complete city, diet and budget.
    Omit allergens or address to preserve existing values.
    Pass an empty list to clear allergens.
    Pass an empty address string to clear the delivery address.
    """

    async with AsyncSessionLocal() as db:
        try:
            user_id = await get_verified_user_id(db)

            # Build only explicitly supplied optional fields.
            profile_data = {
                "city": city,
                "diet": diet,
                "default_budget": default_budget,
            }

            if allergens is not None:
                profile_data["allergens"] = allergens

            if address is not None:
                profile_data["address"] = address

            # Validate using the existing Pydantic schema.
            validated_data = UserProfileRequest(**profile_data)

            profile = await create_or_update_profile(
                user_id,
                validated_data,
                db,
            )

            return {
                "success": True,
                "message": "Profile saved successfully.",
                "profile": {
                    "city": profile.city,
                    "diet": profile.diet,
                    "allergens": profile.allergens,
                    "default_budget": profile.default_budget,
                    "address": profile.address,
                    "latitude": profile.latitude,
                    "longitude": profile.longitude,
                },
            }

        except (ValueError, PermissionError) as exc:
            return {"success": False, "error": str(exc)}
