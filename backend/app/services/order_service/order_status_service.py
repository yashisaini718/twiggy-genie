from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.order import Order


ORDER_STATUS_TRANSITIONS = {
    "PLACED": "ACCEPTED",
    "ACCEPTED": "PREPARING",
    "PREPARING": "OUT_FOR_DELIVERY",
    "OUT_FOR_DELIVERY": "DELIVERED",
}


async def advance_order_status(
    user_id: int,
    order_id: int,
    db: AsyncSession
):
    try:
        result = await db.execute(
            select(Order).where(
                Order.id == order_id,
                Order.user_id == user_id
            )
        )

        order = result.scalar_one_or_none()

        if order is None:
            raise ValueError("Order not found.")

        previous_status = order.status
        next_status = ORDER_STATUS_TRANSITIONS.get(previous_status)

        if next_status is None:
            raise ValueError(
                f"Order cannot advance from status {previous_status}."
            )

        order.status = next_status
        order.updated_at = datetime.now(timezone.utc)

        await db.commit()
        await db.refresh(order)

        return {
            "order_id": order.id,
            "previous_status": previous_status,
            "status": order.status,
            "message": f"Order status updated to {order.status}."
        }
    
    except Exception:
            await db.rollback()
            raise