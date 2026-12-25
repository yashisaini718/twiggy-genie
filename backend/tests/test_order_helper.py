from decimal import Decimal

import pytest

from app.utils.order_helper import calculate_delivery_fee


@pytest.mark.parametrize(
    "distance, expected_fee",
    [
        (0, Decimal("40.00")),
        (3000, Decimal("40.00")),
        (4500, Decimal("40.00")),
        (4600, Decimal("50.00")),
        (5500, Decimal("50.00")),
        (5600, Decimal("60.00")),
        (7000, Decimal("70.00")),
        (10000, Decimal("100.00")),
    ],
)
def test_calculate_delivery_fee(distance, expected_fee):
    assert calculate_delivery_fee(distance) == expected_fee


def test_negative_distance():
    with pytest.raises(ValueError):
        calculate_delivery_fee(-100)