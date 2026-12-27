from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.cart import Cart, CartItem
from app.models.dish import Dish
from app.models.restaurant import Restaurant
from app.models.user import UserProfile
from app.utils.order_helper import validate_dish_for_profile



async def get_user_cart(user_id: int, db: AsyncSession):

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
        .execution_options(populate_existing=True)
    )

    cart = result.scalar_one_or_none()

    # User doesn't have an active cart yet
    if cart is None:
        return {
            "cart_id": None,
            "restaurant": None,
            "items": [],
            "subtotal": Decimal("0.00")
        }

    items = []
    subtotal = Decimal("0.00")

    for item in cart.items:

        line_total = item.unit_price * item.quantity
        subtotal += line_total # type: ignore

        items.append({
            "id": item.id,
            "dish_id": item.dish_id,
            "name": item.dish.name,
            "veg_type": item.dish.veg_type,
            "quantity": item.quantity,
            "unit_price": item.unit_price,
            "line_total": line_total
        })

    return {
        "cart_id": cart.id,
        "restaurant": {
            "id": cart.restaurant.id,
            "name": cart.restaurant.name
        },
        "items": items,
        "subtotal": subtotal
    }




async def add_item_to_cart(
    user_id: int,
    dish_id: str,
    quantity: int,
    db: AsyncSession
):
    # 1. Find the requested dish
    result = await db.execute(
        select(Dish).where(Dish.id == dish_id)
    )
    dish = result.scalar_one_or_none()

    if dish is None:
        raise ValueError("Dish not found")

    # 2. Check whether its restaurant is open
    result = await db.execute(
        select(Restaurant).where(
            Restaurant.id == dish.restaurant_id
        )
    )
    restaurant = result.scalar_one_or_none()

    if restaurant is None:
        raise ValueError("Restaurant not found")

    if not restaurant.is_open:
        raise ValueError("Restaurant is currently closed")

    # 2b. Enforce saved dietary and allergen restrictions if the user has a profile
    profile_result = await db.execute(
        select(UserProfile).where(UserProfile.user_id == user_id)
    )
    profile = profile_result.scalar_one_or_none()

    if profile is not None:
        validate_dish_for_profile(dish, profile)

    # 3. Find the user's active cart and eagerly load its items
    result = await db.execute(
        select(Cart)
        .options(selectinload(Cart.items))
        .where(
            Cart.user_id == user_id,
            Cart.status == "active"
        )
        .execution_options(populate_existing=True)
    )

    cart = result.scalar_one_or_none()

    # 4. Create a cart if the user doesn't have one
    if cart is None:
        cart = Cart(
            user_id=user_id,
            restaurant_id=dish.restaurant_id,
            status="active"
        )

        db.add(cart)
        await db.flush()

    # 5. Enforce one restaurant per cart
    elif cart.items:
        if cart.restaurant_id != dish.restaurant_id:
            raise ValueError(
                "Your cart already contains items from another restaurant. "
                "Clear your cart before adding dishes from this restaurant."
            )

    else:
        # Cart is empty, so allow switching restaurants.
        cart.restaurant_id = dish.restaurant_id

    # 6. Check whether this dish is already in the cart
    result = await db.execute(
        select(CartItem).where(
            CartItem.cart_id == cart.id,
            CartItem.dish_id == dish.id
        )
    )
    cart_item = result.scalar_one_or_none()

    if cart_item:
        # Increase existing quantity
        cart_item.quantity += quantity

        if cart_item.quantity > 50:
            raise ValueError("Maximum quantity per dish is 50")

    else:
        # Create a new cart item
        cart_item = CartItem(
            cart_id=cart.id,
            dish_id=dish.id,
            quantity=quantity,
            unit_price=dish.price
        )

        db.add(cart_item)

    # 7. Update cart version
    cart.version += 1

    # 8. Save changes
    await db.commit()

    # 9. Return the updated cart
    return await get_user_cart(user_id, db)


async def update_cart_item(
    user_id: int,
    item_id: int,
    quantity: int,
    db: AsyncSession
):
    result = await db.execute(
        select(CartItem)
        .options(selectinload(CartItem.cart))
        .join(Cart, CartItem.cart_id == Cart.id)
        .where(
            CartItem.id == item_id,
            Cart.user_id == user_id,
            Cart.status == "active"
        )
    )

    cart_item = result.scalar_one_or_none()

    if cart_item is None:
        raise ValueError("Cart item not found")

    cart_item.quantity = quantity
    cart_item.cart.version += 1

    await db.commit()

    return await get_user_cart(user_id, db)


async def remove_cart_item(
    user_id: int,
    item_id: int,
    db: AsyncSession
):
    result = await db.execute(
        select(CartItem)
        .options(selectinload(CartItem.cart))
        .join(Cart, CartItem.cart_id == Cart.id)
        .where(
            CartItem.id == item_id,
            Cart.user_id == user_id,
            Cart.status == "active"
        )
    )

    cart_item = result.scalar_one_or_none()

    if cart_item is None:
        raise ValueError("Cart item not found")

    cart = cart_item.cart

    await db.delete(cart_item)

    cart.version += 1

    await db.commit()

    return await get_user_cart(user_id, db)


async def clear_user_cart(
    user_id: int,
    db: AsyncSession
):
    result = await db.execute(
        select(Cart)
        .options(selectinload(Cart.items))
        .where(
            Cart.user_id == user_id,
            Cart.status == "active"
        )
        .execution_options(populate_existing=True)
    )

    cart = result.scalar_one_or_none()

    if cart is None:
        raise ValueError("Active cart not found")

    # Remove all items through the ORM relationship
    cart.items.clear()

    # Increment cart version
    cart.version += 1

    await db.commit()

    return await get_user_cart(user_id, db)