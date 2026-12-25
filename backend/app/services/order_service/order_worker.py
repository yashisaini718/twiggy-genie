import asyncio
from datetime import datetime, timezone

from sqlalchemy import select

from app.db.database import AsyncSessionLocal
from app.models.order import Order


POLL_INTERVAL_SECONDS = 5

# 1 = real time.
# 60 = one simulated minute passes per real second.
TIME_SCALE = 60

INITIAL_STATUS_DELAY_SECONDS = 5

TRANSITIONS = {
    "PLACED": "ACCEPTED",
    "ACCEPTED": "PREPARING",
    "PREPARING": "OUT_FOR_DELIVERY",
    "OUT_FOR_DELIVERY": "DELIVERED",
}


def get_transition_delay(order: Order) -> float:
    if order.status in {"PLACED", "ACCEPTED"}:
        return INITIAL_STATUS_DELAY_SECONDS

    if order.status == "PREPARING":
        return (
            order.preparation_minutes * 60 / TIME_SCALE
        )

    if order.status == "OUT_FOR_DELIVERY":
        return (
            order.travel_duration_minutes * 60 / TIME_SCALE
        )

    return float("inf")


async def advance_pending_orders():
    async with AsyncSessionLocal() as db:

        result = await db.execute(
            select(Order).where(
                Order.status.in_(TRANSITIONS.keys())
            )
        )

        orders = result.scalars().all()

        now = datetime.now(timezone.utc)

        for order in orders:
            
            print("Order worker polling...")

            updated_at = order.updated_at

            # SQLite can return naive datetime objects.
            if updated_at.tzinfo is None:
                updated_at = updated_at.replace(
                    tzinfo=timezone.utc
                )

            elapsed_seconds = (
                now - updated_at
            ).total_seconds()

            required_delay = get_transition_delay(order)

            print(
                f"Order {order.id}: "
                f"status={order.status}, "
                f"elapsed={elapsed_seconds:.2f}s, "
                f"required={required_delay:.2f}s"
            )

            if elapsed_seconds < required_delay:
                continue

            order.status = TRANSITIONS[order.status]
            order.updated_at = now

        await db.commit()


async def order_status_worker():
    while True:
        try:
            await advance_pending_orders()

        except asyncio.CancelledError:
            raise

        except Exception as exc:
            # Log the error and keep the worker alive.
            print(f"Order worker error: {exc}")

        await asyncio.sleep(POLL_INTERVAL_SECONDS)