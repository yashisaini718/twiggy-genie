from decimal import Decimal
from pydantic import BaseModel, ConfigDict


class CartRestaurantResponse(BaseModel):
    id: str
    name: str


class CartItemResponse(BaseModel):
    id: int
    dish_id: str
    name: str
    veg_type: str
    quantity: int
    unit_price: Decimal
    line_total: Decimal


class CartResponse(BaseModel):
    cart_id: int | None
    restaurant: CartRestaurantResponse | None
    items: list[CartItemResponse]
    subtotal: Decimal

from pydantic import BaseModel, Field


class AddCartItemRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=50)
    # ge=1 means quantity must be at least 1. 
    # le=50 is a reasonable limit to prevent accidental huge quantities.


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(ge=1, le=50)