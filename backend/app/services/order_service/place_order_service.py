

from decimal import Decimal
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.cart import Cart, CartItem
from app.models.user import UserProfile
from app.models.confirmation import Confirmation
from app.models.order import Order, OrderItem

from app.utils.order_helper import (
    validate_dish_for_profile, 
    calculate_cart_subtotal, 
)


async def place_order(
    user_id: int,
    confirmation_id: str,
    db: AsyncSession
):
    try:
        # 1. Fetch and lock the confirmation.
        confirmation_result = await db.execute(
            select(Confirmation)
            .where(
                Confirmation.id == confirmation_id,
                Confirmation.user_id == user_id
            )
            .with_for_update()
        )

        confirmation = confirmation_result.scalar_one_or_none()

        if confirmation is None:
            raise ValueError("Invalid confirmation ID.")

        # SQLite may return naive datetimes even when timezone=True.
        now = datetime.now(timezone.utc)
        expires_at = confirmation.expires_at

        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        if expires_at <= now:
            raise ValueError("This order preview has expired. Please preview again.")

        if confirmation.consumed_at is not None:
            raise ValueError("This confirmation has already been used.")

        # 2. Fetch the user's active cart and its items.
        cart_result = await db.execute(
            select(Cart)
            .options(
                selectinload(Cart.items).selectinload(CartItem.dish),
                selectinload(Cart.restaurant)
            )
            .where(
                Cart.id == confirmation.cart_id,
                Cart.user_id == user_id,
                Cart.status == "active"
            )
            .with_for_update()
        )

        cart = cart_result.scalar_one_or_none()

        if cart is None or not cart.items:
            raise ValueError("The confirmed cart is no longer available.")

        # 3. Ensure the cart has not changed since preview.
        if cart.version != confirmation.cart_version:
            raise ValueError(
                "Your cart has changed since the preview. Please preview your order again."
            )

        # 4. Revalidate the restaurant.
        restaurant = cart.restaurant

        if restaurant is None or not restaurant.is_open:
            raise ValueError("Restaurant is currently closed.")

        # 5. Fetch the current user profile and revalidate constraints.
        profile_result = await db.execute(
            select(UserProfile).where(UserProfile.user_id == user_id)
        )
        profile = profile_result.scalar_one_or_none()

        if (
            profile is None
            or not profile.address 
            or profile.latitude is None 
            or profile.longitude is None
        ):
            raise ValueError("Please add a delivery address to your profile.")

        for cart_item in cart.items:
            if cart_item.dish is None:
                raise ValueError(
                    f"Dish {cart_item.dish_id} is no longer available."
                )

            validate_dish_for_profile(cart_item.dish, profile)

        # 6. Recalculate the subtotal from the cart's price snapshots.
        subtotal = calculate_cart_subtotal(cart)
        expected_total = subtotal + confirmation.delivery_fee

        if expected_total != confirmation.total_amount:
            raise ValueError(
                "Order total does not match the confirmation. Please preview again."
            )

        if expected_total > Decimal(str(profile.default_budget)):
            raise ValueError(
                "Order exceeds your current budget. Please review your profile and cart."
            )

        # 7. Create the order.
        order = Order(
            user_id=user_id,
            restaurant_id=cart.restaurant_id,
            status="PLACED",
            subtotal=subtotal,
            delivery_fee=confirmation.delivery_fee,
            total_amount=confirmation.total_amount,
            delivery_address=profile.address,
            preparation_minutes=confirmation.preparation_minutes,
            travel_duration_minutes=confirmation.travel_duration_minutes,
        )

        db.add(order)
        await db.flush()  # Generates order.id without committing.

        # 8. Copy cart items into order items.
        response_items = []

        for cart_item in cart.items:
            dish = cart_item.dish
            unit_price = Decimal(str(cart_item.unit_price))

            order_item = OrderItem(
                order_id=order.id,
                dish_id=dish.id,
                dish_name=dish.name,
                quantity=cart_item.quantity,
                unit_price=unit_price,
            )

            db.add(order_item)

            response_items.append({
                "dish_id": dish.id,
                "dish_name": dish.name,
                "quantity": cart_item.quantity,
                "unit_price": unit_price,
            })

        # 9. Consume confirmation and check out the cart.
        confirmation.consumed_at = now
        cart.status = "checked_out"

        await db.commit()
        await db.refresh(order)

        # 10. Return order details.
        return {
            "order_id": order.id,
            "status": order.status,
            "restaurant_name": restaurant.name,
            "items": response_items,
            "subtotal": subtotal,
            "delivery_fee": confirmation.delivery_fee,
            "total_amount": confirmation.total_amount,
            "delivery_address": order.delivery_address,
            "created_at": order.created_at,
        }

    except Exception:
        await db.rollback()
        raise