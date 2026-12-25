
from decimal import Decimal, ROUND_CEILING


def calculate_delivery_fee(distance_meters: float) -> Decimal:
    """
    ₹40 for distance up to 4.5 km.
    Add ₹5 for every subsequent kilometre or part thereof.
    """

    if distance_meters < 0:
        raise ValueError("Distance cannot be negative.")

    distance_km = Decimal(str(distance_meters)) / Decimal("1000")

    base_fee = Decimal("40.00")

    if distance_km <= Decimal("4.5"):
        return base_fee

    additional_km = (
        distance_km - Decimal("4.5")
    ).to_integral_value(rounding=ROUND_CEILING)

    return base_fee + (additional_km * Decimal("5.00"))


def validate_dish_for_profile(dish, profile):
    """Enforce the user's saved dietary and allergen preferences."""

    diet = profile.diet

    if diet == "veg" and dish.veg_type != "veg":
        raise ValueError(f"{dish.name} is not suitable for a vegetarian diet")

    if diet == "jain" and not dish.jain_friendly:
        raise ValueError(f"{dish.name} is not Jain-friendly")

    if diet == "eggetarian" and dish.veg_type == "nonveg":
        raise ValueError(f"{dish.name} is not suitable for an eggetarian diet")

    # nonveg users can order all three dish types.

    user_allergens = {
        allergen.strip().casefold()
        for allergen in (profile.allergens or [])
    }

    dish_allergens = {
        allergen.strip().casefold()
        for allergen in (dish.allergens or [])
    }

    conflicts = user_allergens.intersection(dish_allergens)

    if conflicts:
        raise ValueError(
            f"{dish.name} contains your allergen(s): "
            f"{', '.join(sorted(conflicts))}"
        )


def calculate_cart_subtotal(cart):
    subtotal = Decimal("0.00")

    for cart_item in cart.items:
        if cart_item.dish is None:
            raise ValueError(
                f"Dish {cart_item.dish_id} is no longer available"
            )

        if cart_item.quantity < 1:
            raise ValueError("Cart contains an invalid quantity")

        unit_price = Decimal(str(cart_item.unit_price))

        if unit_price < 0:
            raise ValueError("Cart contains an invalid item price")

        subtotal += unit_price * cart_item.quantity

    return subtotal.quantize(Decimal("0.01"))