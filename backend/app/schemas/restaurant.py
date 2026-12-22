from typing import Generic, TypeVar, TYPE_CHECKING

from pydantic import BaseModel, ConfigDict

from app.schemas import PaginatedResponse
from app.schemas.dish import DishRead
    

T = TypeVar("T")


# -----------------------------
# Restaurant schemas
# -----------------------------

class RestaurantRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    city: str
    cuisine: str
    description: str
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    price_band: int

# -----------------------------
# Restaurant menu response
# -----------------------------

class RestaurantMenuResponse(BaseModel):
    restaurant: RestaurantRead
    dishes: PaginatedResponse[DishRead]
