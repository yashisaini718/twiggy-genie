import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.mark.asyncio
async def test_eval_token_creates_fresh_users():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        payload = {
            "diet": "veg",
            "allergens": ["peanuts"],
            "city": "Mumbai",
            "budget": 500,
        }

        response1 = await client.post(
            "/api/eval/token",
            json=payload,
        )

        response2 = await client.post(
            "/api/eval/token",
            json=payload,
        )

    assert response1.status_code == 200
    assert response2.status_code == 200

    assert list(response1.json().keys()) == ["token"]
    assert list(response2.json().keys()) == ["token"]

    assert response1.json()["token"] != response2.json()["token"]


@pytest.mark.asyncio
async def test_eval_token_rejects_invalid_diet():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/eval/token",
            json={
                "diet": "invalid",
                "allergens": [],
                "city": "Mumbai",
                "budget": 500,
            },
        )

    assert response.status_code == 422