from typing import Literal

from pydantic import BaseModel, Field


class EvalTokenRequest(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]

    allergens: list[str] = Field(default_factory=list)

    city: str = Field(min_length=1, max_length=100)

    budget: int = Field(ge=0)


class EvalTokenResponse(BaseModel):
    token: str
