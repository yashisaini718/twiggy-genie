from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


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

class PlaceOrderRequest(BaseModel):
    confirmation_id: str
    approved: bool = Field(
        description="Must be true to explicitly approve placing the order."
    )


class OrderItemResponse(BaseModel):
    dish_id: str
    dish_name: str
    quantity: int
    unit_price: Decimal


class PlaceOrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    order_id: int
    status: str
    restaurant_name: str
    items: list[OrderItemResponse]
    subtotal: Decimal
    delivery_fee: Decimal
    total_amount: Decimal
    delivery_address: str
    created_at: datetime

class OrderTrackingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    order_id: int
    status: str
    restaurant_name: str
    items: list[OrderItemResponse]
    subtotal: Decimal
    delivery_fee: Decimal
    total_amount: Decimal
    delivery_address: str
    created_at: datetime
    updated_at: datetime


class OrderCancellationResponse(BaseModel):
    order_id: int
    status: str
    message: str

class OrderStatusUpdateResponse(BaseModel):
    order_id: int
    previous_status: str
    status: str
    message: str