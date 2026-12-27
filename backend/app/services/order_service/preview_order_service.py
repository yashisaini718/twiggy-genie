
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.cart import Cart, CartItem
from app.models.user import UserProfile
from app.models.confirmation import Confirmation

from app.utils.order_helper import (
    validate_dish_for_profile, 
    calculate_cart_subtotal, 
    calculate_delivery_fee
)

from app.services.geocoding_routing_service import (
    get_route,
    RoutingError,
)



async def preview_order(user_id: int, db: AsyncSession):

    try:
        # Fetch authenticated user's active cart.
        result = await db.execute(
            select(Cart)
            .options(
                selectinload(Cart.items).selectinload(CartItem.dish),
                selectinload(Cart.restaurant)
            )
            .where(
                Cart.user_id == user_id,
                Cart.status == "active"
            )
        )

        cart = result.scalar_one_or_none()

        if cart is None or not cart.items:
            raise ValueError("Your cart is empty")

        # Fetch user's profile.
        profile_result = await db.execute(
            select(UserProfile).where(
                UserProfile.user_id == user_id
            )
        )

        profile = profile_result.scalar_one_or_none()

        if profile is None:
            raise ValueError("Please create your profile first")

        if (
            not profile.address 
            or not profile.address.strip() 
            or profile.latitude is None 
            or profile.longitude is None
        ):
            raise ValueError("Please add a delivery address")

        # Validate restaurant.
        restaurant = cart.restaurant

        if restaurant is None or not restaurant.is_open:
            raise ValueError("Restaurant is currently closed")

        
        # Validate every dish against the user's preferences.
        for cart_item in cart.items:
            if cart_item.dish is None:
                raise ValueError(
                    f"Dish {cart_item.dish_id} is no longer available"
                )

            validate_dish_for_profile(cart_item.dish, profile)

        preparation_minutes = max(
            item.dish.prep_minutes
            for item in cart.items
        )
        # Calculate subtotal using cart item price snapshots.
        subtotal = calculate_cart_subtotal(cart)


        # Ensure the user has a geocoded delivery address.
        if (
            not profile.address
            or profile.latitude is None
            or profile.longitude is None
        ):
            raise ValueError(
                "Please add a valid delivery address to your profile."
            )


        # Ensure restaurant coordinates are available.
        if (
            cart.restaurant.lat is None
            or cart.restaurant.lng is None
        ):
            raise ValueError(
                "Restaurant location is unavailable."
            )


        # Calculate road distance and travel time using OSRM.
        try:
            route = await get_route(
                origin_latitude=cart.restaurant.lat,
                origin_longitude=cart.restaurant.lng,
                destination_latitude=profile.latitude,
                destination_longitude=profile.longitude,
            )

        except RoutingError as exc:
            raise ValueError(
                "Unable to calculate delivery distance. Please try again."
            ) from exc


        # Calculate delivery fee using actual road distance.
        delivery_fee = calculate_delivery_fee(route.distance_meters)

        # Final amount.
        total_amount = subtotal + delivery_fee

        # Check user's default budget.
        if total_amount > Decimal(str(profile.default_budget)):
            raise ValueError(
                f"Order total ₹{total_amount} exceeds your budget "
                f"of ₹{profile.default_budget}."
            )

        # Prepare response items.
        preview_items = []

        for cart_item in cart.items:
            unit_price = Decimal(str(cart_item.unit_price))
            line_total = unit_price * cart_item.quantity

            preview_items.append({
                "dish_id": cart_item.dish_id,
                "dish_name": cart_item.dish.name,
                "quantity": cart_item.quantity,
                "unit_price": unit_price,
                "line_total": line_total
            })

        # Save confirmation.
        distance_km = (
            Decimal(str(route.distance_meters)) / Decimal("1000")
        ).quantize(Decimal("0.01"))

        confirmation = Confirmation(
            user_id=user_id,
            cart_id=cart.id,
            cart_version=cart.version,
            delivery_fee=delivery_fee,
            distance_km=distance_km,
            total_amount=total_amount,
            preparation_minutes=preparation_minutes,
            travel_duration_minutes=route.duration_minutes,
        )

        db.add(confirmation)

        await db.commit()
        await db.refresh(confirmation)

        return {
            "confirmation_id": confirmation.id,
            "expires_at": confirmation.expires_at,
            "restaurant": {
                "id": restaurant.id,
                "name": restaurant.name
            },
            "items": preview_items,
            "subtotal": subtotal,
            "delivery_fee": delivery_fee,
            "total_amount": total_amount,
            "distance_km": distance_km,
            "preparation_minutes": preparation_minutes,
            "travel_duration_minutes": route.duration_minutes,
            "estimated_delivery_minutes": (
                preparation_minutes + route.duration_minutes
            )
        }

    except Exception:
        await db.rollback()
        raise
