
import pytest


@pytest.mark.asyncio
async def test_add_item_creates_new_cart(test_client):

    response = await test_client.post(
        "/api/cart/items",
        json={
            "dish_id": "D0001",
            "quantity": 2,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["cart_id"] is not None
    assert data["restaurant"]["id"] == "R001"

    assert len(data["items"]) == 1

    item = data["items"][0]

    assert item["dish_id"] == "D0001"
    assert item["quantity"] == 2
    assert float(item["unit_price"]) == 250.00
    assert float(item["line_total"]) == 500.00
    assert float(data["subtotal"]) == 500.00


@pytest.mark.asyncio
async def test_add_same_dish_increases_quantity(test_client):

    # First request
    await test_client.post(
        "/api/cart/items",
        json={"dish_id": "D0001", "quantity": 2},
    )

    # Second request
    response = await test_client.post(
        "/api/cart/items",
        json={"dish_id": "D0001", "quantity": 3},
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data["items"]) == 1
    assert data["items"][0]["quantity"] == 5
    assert float(data["subtotal"]) == 1250.00


@pytest.mark.asyncio
async def test_add_different_dish_from_same_restaurant(test_client):

    await test_client.post(
        "/api/cart/items",
        json={"dish_id": "D0001", "quantity": 1},
    )

    response = await test_client.post(
        "/api/cart/items",
        json={"dish_id": "D0002", "quantity": 2},
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data["items"]) == 2
    assert float(data["subtotal"]) == 350.00


@pytest.mark.asyncio
async def test_cannot_add_dish_from_another_restaurant(test_client):

    await test_client.post(
        "/api/cart/items",
        json={"dish_id": "D0001", "quantity": 1},
    )

    response = await test_client.post(
        "/api/cart/items",
        json={"dish_id": "D0003", "quantity": 1},
    )

    assert response.status_code == 400

    assert "another restaurant" in response.json()["detail"]


@pytest.mark.asyncio
async def test_add_nonexistent_dish(test_client):

    response = await test_client.post(
        "/api/cart/items",
        json={"dish_id": "D9999", "quantity": 1},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Dish not found"


@pytest.mark.asyncio
async def test_cannot_add_dish_from_closed_restaurant(test_client):

    response = await test_client.post(
        "/api/cart/items",
        json={"dish_id": "D0004", "quantity": 1},
    )

    assert response.status_code == 400
    assert "closed" in response.json()["detail"]


@pytest.mark.asyncio
async def test_quantity_must_be_at_least_one(test_client):

    response = await test_client.post(
        "/api/cart/items",
        json={"dish_id": "D0001", "quantity": 0},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_quantity_cannot_exceed_50(test_client):

    response = await test_client.post(
        "/api/cart/items",
        json={"dish_id": "D0001", "quantity": 51},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_cumulative_quantity_cannot_exceed_50(test_client):

    await test_client.post(
        "/api/cart/items",
        json={"dish_id": "D0001", "quantity": 30},
    )

    response = await test_client.post(
        "/api/cart/items",
        json={"dish_id": "D0001", "quantity": 21},
    )

    assert response.status_code == 400
    assert "Maximum quantity" in response.json()["detail"]


import pytest


@pytest.mark.asyncio
async def test_update_cart_item_quantity(test_client):
    # First, add a dish
    response = await test_client.post(
        "/api/cart/items",
        json={"dish_id": "D0001", "quantity": 2}
    )
    assert response.status_code == 200

    item_id = response.json()["items"][0]["id"]

    # Update its quantity
    response = await test_client.patch(
        f"/api/cart/items/{item_id}",
        json={"quantity": 5}
    )

    assert response.status_code == 200
    data = response.json()

    assert len(data["items"]) == 1
    assert data["items"][0]["quantity"] == 5
    assert float(data["items"][0]["line_total"]) == (
        float(data["items"][0]["unit_price"]) * 5
    )


@pytest.mark.asyncio
async def test_update_cart_item_invalid_quantity(test_client):
    response = await test_client.post(
        "/api/cart/items",
        json={"dish_id": "D0001", "quantity": 2}
    )
    item_id = response.json()["items"][0]["id"]

    response = await test_client.patch(
        f"/api/cart/items/{item_id}",
        json={"quantity": 0}
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_update_nonexistent_cart_item(test_client):
    response = await test_client.patch(
        "/api/cart/items/99999",
        json={"quantity": 3}
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_delete_cart_item(test_client):
    response = await test_client.post(
        "/api/cart/items",
        json={"dish_id": "D0001", "quantity": 2}
    )
    item_id = response.json()["items"][0]["id"]

    response = await test_client.delete(
        f"/api/cart/items/{item_id}"
    )

    assert response.status_code == 200

    data = response.json()
    assert data["items"] == []
    assert float(data["subtotal"]) == 0.0


@pytest.mark.asyncio
async def test_delete_nonexistent_cart_item(test_client):
    response = await test_client.delete(
        "/api/cart/items/99999"
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_clear_cart(test_client):
    # Add two different dishes from the same restaurant
    await test_client.post(
        "/api/cart/items",
        json={"dish_id": "D0001", "quantity": 2}
    )
    await test_client.post(
        "/api/cart/items",
        json={"dish_id": "D0002", "quantity": 1}
    )

    response = await test_client.delete("/api/cart")

    assert response.status_code == 200

    data = response.json()
    assert data["items"] == []
    assert float(data["subtotal"]) == 0.0


@pytest.mark.asyncio
async def test_clear_empty_cart(test_client):
    response = await test_client.delete("/api/cart")

    assert response.status_code == 404
