from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.order import Order, OrderItem


async def track_order(
    user_id: int,
    order_id: int,
    db: AsyncSession
):
    result = await db.execute(
        select(Order)
        .options(
            selectinload(Order.items),
            selectinload(Order.restaurant)
        )
        .where(
            Order.id == order_id,
            Order.user_id == user_id
        )
    )

    order = result.scalar_one_or_none()

    if order is None:
        raise ValueError("Order not found.")

    return {
        "order_id": order.id,
        "status": order.status,
        "restaurant_name": order.restaurant.name,
        "items": [
            {
                "dish_id": item.dish_id,
                "dish_name": item.dish_name,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
            }
            for item in order.items
        ],
        "subtotal": order.subtotal,
        "delivery_fee": order.delivery_fee,
        "total_amount": order.total_amount,
        "delivery_address": order.delivery_address,
        "created_at": order.created_at,
        "updated_at": order.updated_at,
    }


async def cancel_order(
    user_id: int,
    order_id: int,
    db: AsyncSession
):
    try:
        result = await db.execute(
            select(Order)
            .where(
                Order.id == order_id,
                Order.user_id == user_id
            )
            .with_for_update()
        )

        order = result.scalar_one_or_none()

        if order is None:
            raise ValueError("Order not found.")

        # Only allow cancellation before preparation begins.
        cancellable_statuses = {"PLACED", "ACCEPTED"}

        if order.status not in cancellable_statuses:
            raise ValueError(
                f"Order cannot be cancelled because its status is {order.status}."
            )

        order.status = "CANCELLED"

        await db.commit()
        await db.refresh(order)

        return {
            "order_id": order.id,
            "status": order.status,
            "message": "Your order has been cancelled successfully."
        }

    except Exception:
        await db.rollback()
        raise