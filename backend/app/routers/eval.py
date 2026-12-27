from uuid import uuid4
import secrets

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.models.user import User, UserProfile
from app.schemas.eval import (
    EvalTokenRequest,
    EvalTokenResponse,
)
from app.core.security import (
    hash_password,
    create_access_token,
)


router = APIRouter(
    prefix="/api/eval",
    tags=["Evaluation"],
)


@router.post(
    "/token",
    response_model=EvalTokenResponse,
)
async def create_eval_token(
    payload: EvalTokenRequest,
    db: AsyncSession = Depends(get_db),
):
    # 1. Generate a unique email for every evaluation user
    email = f"eval-{uuid4().hex}@twiggy.local"

    # 2. Generate a random password.
    # Evaluators authenticate using the returned JWT,
    # not this password.
    random_password = secrets.token_urlsafe(32)

    # 3. Create the user
    user = User(
        email=email,
        password_hash=hash_password(random_password),
    )

    db.add(user)

    # Get the generated user ID before creating the profile
    await db.flush()

    # 4. Create the user's profile
    profile = UserProfile(
        user_id=user.id,
        city=payload.city.strip(),
        diet=payload.diet,
        allergens=payload.allergens,
        default_budget=payload.budget,
    )

    db.add(profile)

    # 5. Save both records
    await db.commit()

    # 6. Generate a JWT using existing authentication logic
    token = create_access_token(user.id)

    # 7. Return exactly {"token": "..."}
    return EvalTokenResponse(token=token)