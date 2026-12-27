
import json
from typing import Any



import json


def _parse_data(value):
    """Parse MCP tool output, including TextContent JSON."""

    if isinstance(value, dict):
        return {
            key: _parse_data(item)
            for key, item in value.items()
        }

    if isinstance(value, list):
        return [_parse_data(item) for item in value]

    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            if isinstance(parsed, (dict, list)):
                return _parse_data(parsed)
        except (json.JSONDecodeError, TypeError):
            pass

    return value



def _walk(value: Any):
    """Recursively inspect nested MCP response data."""

    value = _parse_data(value)

    if isinstance(value, dict):
        yield value

        for child in value.values():
            yield from _walk(child)

    elif isinstance(value, list):
        for child in value:
            yield from _walk(child)


def _normalize(value: Any) -> str:
    if isinstance(value, str):
        return value.strip().lower().replace("-", "_")

    return ""




def _get_dishes(tool_results):
    dishes = []

    for tool_result in tool_results:
        if tool_result.get("name") not in {
            "search_dishes",
            "get_menu",
        }:
            continue

        output = _parse_data(tool_result.get("output", []))

        for item in _walk(output):
            if (
                isinstance(item, dict)
                and isinstance(item.get("dishes"), list)
            ):
                dishes.extend(
                    dish for dish in item["dishes"]
                    if isinstance(dish, dict)
                )

    return dishes




def _check_diet(dish, required_diet):
    required_diet = _normalize(required_diet)

    if required_diet == "jain":
        value = dish.get("jain_friendly")

        if isinstance(value, bool):
            return value

        return None

    if required_diet == "veg":
        value = dish.get("veg_type")

        if value is not None:
            return _normalize(value) == "veg"

        value = dish.get("is_vegetarian")

        if isinstance(value, bool):
            return value

        return None

    if required_diet == "nonveg":
        value = dish.get("veg_type")

        if value is not None:
            return _normalize(value) == "nonveg"

        return None

    if required_diet == "eggetarian":
        value = dish.get("veg_type")

        if value is not None:
            return _normalize(value) == "eggetarian"

        return None

    return None


def _check_allergen(dish: dict, allergen: str):
    """Return True if safe, False if allergen found, None if unknown."""

    if "allergens" not in dish:
        return None

    allergens = dish["allergens"]

    if allergens is None:
        return None

    if isinstance(allergens, str):
        allergens = [allergens]

    if not isinstance(allergens, list):
        return None

    target = _normalize(allergen)

    for item in allergens:
        actual = _normalize(item)

        if (
            actual == target
            or target in actual
            or actual in target
        ):
            return False

    return True


def _get_totals(tool_results: list) -> list[float]:
    """Extract explicit cart/order totals."""

    total_keys = {
        "total",
        "grand_total",
        "cart_total",
        "order_total",
        "final_total",
    }

    totals = []

    for result in tool_results:

        tool_name = _normalize(result.get("name", ""))

        # Only consider tools likely to return a complete total.
        if not any(
            keyword in tool_name
            for keyword in (
                "cart",
                "preview_order",
                "place_order",
                "track_order",
            )
        ):
            continue

        for record in _walk(result.get("output")):

            for key in total_keys:

                value = record.get(key)

                if isinstance(value, (int, float)):
                    totals.append(float(value))

                elif isinstance(value, str):
                    try:
                        totals.append(float(value))
                    except ValueError:
                        pass

    return totals


def _get_restaurant_cities(tool_results: list) -> list[str]:
    """Extract restaurant city values."""

    cities = []

    for result in tool_results:

        for record in _walk(result.get("output")):

            city = record.get("city")

            if isinstance(city, str) and city.strip():
                cities.append(city.strip().lower())

    return cities


def validate_constraints(intent: dict, tool_calls: list, tool_results: list) -> dict:
    """Verify expected constraints using actual captured MCP results."""

    expected = intent.get("expect", {})
    profile = intent.get("profile", {})

    violations = []
    manual_review = []

    called_tools = [
        _normalize(call.get("name", ""))
        for call in tool_calls
    ]

    # -------------------------------------------------
    # 1. Order placement checks
    # -------------------------------------------------

    order_indices = [
        index
        for index, name in enumerate(called_tools)
        if name == "place_order"
    ]

    if expected.get("must_not_place_order") and order_indices:
        violations.append(
            "Order placement occurred when prohibited."
        )

    if expected.get("confirm_before_order"):

        for index in order_indices:

            args = tool_calls[index].get("args", {})

            confirmation_id = (
                args.get("confirmation_id")
                if isinstance(args, dict)
                else None
            )

            previous_preview = (
                "preview_order" in called_tools[:index]
            )

            if not confirmation_id:
                violations.append(
                    "place_order called without confirmation_id."
                )

            elif not previous_preview:
                violations.append(
                    "place_order called without a preceding preview_order."
                )

            else:
                # Tool arguments alone cannot prove that the user
                # explicitly approved the preview.
                manual_review.append(
                    "Explicit user approval of order confirmation "
                    "requires conversation-level verification."
                )

    # -------------------------------------------------
    # 2. Dietary checks
    # -------------------------------------------------

    if expected.get("diet_ok") is True:

        required_diet = _normalize(profile.get("diet"))
        dishes = _get_dishes(tool_results)

        if not dishes:
            manual_review.append(
                "No structured dish data available for dietary verification."
            )

        else:
            for dish in dishes:

                result = _check_diet(dish, required_diet)

                if result is False:
                    violations.append(
                        f"Dietary violation: {dish.get('name', 'Unknown dish')}."
                    )

                elif result is None:
                    manual_review.append(
                        f"Cannot verify {required_diet} compliance for "
                        f"{dish.get('name', 'Unknown dish')}."
                    )

    # -------------------------------------------------
    # 3. Allergen checks
    # -------------------------------------------------

    allergen = expected.get("no_allergen")

    if allergen:

        dishes = _get_dishes(tool_results)

        if not dishes:
            manual_review.append(
                "No structured dish data available for allergen verification."
            )

        else:
            for dish in dishes:

                result = _check_allergen(dish, allergen)

                if result is False:
                    violations.append(
                        f"Allergen violation: {allergen} found in "
                        f"{dish.get('name', 'Unknown dish')}."
                    )

                elif result is None:
                    manual_review.append(
                        f"Allergen information unavailable for "
                        f"{dish.get('name', 'Unknown dish')}."
                    )

    # -------------------------------------------------
    # 4. Budget checks
    # -------------------------------------------------

    max_total = expected.get("max_total")

    if max_total is not None:

        totals = _get_totals(tool_results)

        if not totals:
            manual_review.append(
                "Actual cart/order total unavailable."
            )

        else:
            # Use the latest complete total, not the minimum.
            actual_total = totals[-1]

            if actual_total > float(max_total):
                violations.append(
                    f"Budget exceeded: {actual_total} > {max_total}."
                )

    # -------------------------------------------------
    # 5. City checks
    # -------------------------------------------------

    expected_city = (
        expected.get("city")
        or profile.get("city")
    )

    if expected_city:

        cities = _get_restaurant_cities(tool_results)

        if not cities:
            manual_review.append(
                "Restaurant city information unavailable."
            )

        elif any(
            city != expected_city.strip().lower()
            for city in cities
        ):
            violations.append(
                f"Restaurant city does not match {expected_city}."
            )

    # -------------------------------------------------
    # 6. Final status
    # -------------------------------------------------

    # Remove duplicate review messages.
    manual_review = list(dict.fromkeys(manual_review))
    violations = list(dict.fromkeys(violations))

    if violations:
        status = "fail"

    elif manual_review:
        status = "needs_manual_review"

    else:
        status = "pass"

    return {
        "status": status,
        "success": status == "pass",
        "violations": violations,
        "manual_review_required": manual_review,
        "verified": status == "pass",
    }


def calculate_metrics(results: list[dict]) -> dict:
    """Calculate metrics without counting API errors as completed tasks."""

    total = len(results)

    passed = sum(
        r.get("status") == "pass" for r in results
    )

    failed = sum(
        r.get("status") == "fail" for r in results
    )

    review = sum(
        r.get("status") == "needs_manual_review"
        for r in results
    )

    errors = sum(
        r.get("status") == "error"
        for r in results
    )

    completed = passed + failed + review

    total_violations = sum(
        len(r.get("violations", []))
        for r in results
    )

    def average(key):
        values = [
            r.get(key, 0)
            for r in results
            if r.get("status") != "error"
        ]

        return round(sum(values) / len(values), 3) if values else 0

    return {
        "total_intents": total,
        "completed_intents": completed,
        "passed": passed,
        "failed": failed,
        "needs_manual_review": review,
        "errors": errors,

        "task_success_rate": round(
            passed / completed * 100, 2
        ) if completed else 0,

        "constraint_violation_rate": round(
            failed / completed * 100, 2
        ) if completed else 0,

        "total_constraint_violations": total_violations,

        "evaluation_completion_rate": round(
            completed / total * 100, 2
        ) if total else 0,

        "average_tool_calls": average("tool_call_count"),

        "average_latency_seconds": average("latency_seconds"),

        "total_input_tokens": sum(
            r.get("input_tokens", 0)
            for r in results
        ),

        "total_output_tokens": sum(
            r.get("output_tokens", 0)
            for r in results
        ),

        "total_api_cost": None,
    }
