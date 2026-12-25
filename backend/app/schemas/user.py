from typing import Literal

from pydantic import BaseModel, Field, ConfigDict


DietType = Literal["veg", "jain", "eggetarian", "nonveg"]


class UserProfileRequest(BaseModel):
    city: str = Field(min_length=2, max_length=100)
    diet: DietType
    allergens: list[str] = Field(default_factory=list)
    default_budget: int = Field(gt=0)
    address: str | None = None

class UserProfileResponse(BaseModel):
    user_id: int
    city: str
    diet: DietType
    allergens: list[str]
    default_budget: int
    address: str | None
    latitude: float | None = None
    longitude: float | None = None


    model_config = ConfigDict(from_attributes=True)

