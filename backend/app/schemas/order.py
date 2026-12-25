from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class OrderPreviewItem(BaseModel):
    dish_id: str
    dish_name: str
    quantity: int
    unit_price: Decimal
    line_total: Decimal


class OrderPreviewRestaurant(BaseModel):
    id: str
    name: str


class OrderPreviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    confirmation_id: str
    expires_at: datetime
    restaurant: OrderPreviewRestaurant
    items: list[OrderPreviewItem]
    subtotal: Decimal
    delivery_fee: Decimal
    total_amount: Decimal
    distance_km: Decimal
    travel_duration_minutes: int