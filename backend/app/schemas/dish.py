from decimal import Decimal
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, field_serializer


T = TypeVar("T")

# -----------------------------
# Dish schemas
# -----------------------------

class DishRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: Decimal
    prep_minutes: int
    rating: float

    @field_serializer("price")
    def serialize_price(self, value: Decimal) -> float:
        return float(value)