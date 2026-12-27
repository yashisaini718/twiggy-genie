import json
from decimal import Decimal
from typing import Any
from unittest.mock import patch

import pytest
import pytest_asyncio
from fastmcp.client import Client
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

from app.agent import discover_mcp_tools, open_mcp_adapter
from app.db.base import Base
from app.mcp_server.auth import _current_user_id
from app.mcp_server.server import mcp
from app.mcp_server.tools import dishes as dish_tools
from app.models.dish import Dish
from app.models.restaurant import Restaurant
from app.models.user import User, UserProfile


def _parse_tool_json(content: Any) -> dict[str, Any]:
    if isinstance(content, list):
        text = "\n".join(
            block["text"]
            for block in content
            if isinstance(block, dict) and block.get("type") == "text"
        )
    else:
        text = str(content)
    return json.loads(text)


@pytest_asyncio.fixture
async def dish_search_env():
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with session_factory() as db:
        nonveg_user = User(email="nonveg-search@example.com", password_hash="h1")
        veg_user = User(email="veg-search@example.com", password_hash="h2")
        jain_user = User(email="jain-search@example.com", password_hash="h3")
        peanut_user = User(email="peanut-search@example.com", password_hash="h4")
        db.add_all([nonveg_user, veg_user, jain_user, peanut_user])
        await db.flush()

        db.add_all([
            UserProfile(
                user_id=nonveg_user.id,
                city="Mumbai",
                diet="nonveg",
                allergens=[],
                default_budget=800,
                address="Bandra, Mumbai",
                latitude=19.06,
                longitude=72.83,
            ),
            UserProfile(
                user_id=veg_user.id,
                city="Mumbai",
                diet="veg",
                allergens=[],
                default_budget=800,
                address="Andheri, Mumbai",
                latitude=19.11,
                longitude=72.85,
            ),
            UserProfile(
                user_id=jain_user.id,
                city="Mumbai",
                diet="jain",
                allergens=[],
                default_budget=800,
                address="Dadar, Mumbai",
                latitude=19.02,
                longitude=72.84,
            ),
            UserProfile(
                user_id=peanut_user.id,
                city="Mumbai",
                diet="nonveg",
                allergens=["peanut"],
                default_budget=800,
                address="Powai, Mumbai",
                latitude=19.12,
                longitude=72.90,
            ),
            Restaurant(
                id="R020",
                name="Green House 20",
                city="Mumbai",
                cuisine="Mughlai",
                description="Authentic biryanis",
                lat=19.076,
                lng=72.877,
                rating=4.6,
                open_hours="11:00-23:30",
                is_open=True,
                price_band=2,
            ),
            Restaurant(
                id="R004",
                name="Royal Corner 4",
                city="Hyderabad",
                cuisine="Hyderabadi",
                description="Hyderabadi classics",
                lat=17.385,
                lng=78.486,
                rating=4.5,
                open_hours="11:00-23:00",
                is_open=True,
                price_band=2,
            ),
            Restaurant(
                id="R099",
                name="Closed Mumbai Kitchen",
                city="Mumbai",
                cuisine="Indian",
                description="Closed spot",
                lat=19.08,
                lng=72.88,
                rating=4.0,
                open_hours="10:00-22:00",
                is_open=False,
                price_band=2,
            ),
            Dish(
                id="D0478",
                restaurant_id="R020",
                name="Hyderabadi Chicken Biryani",
                veg_type="nonveg",
                jain_friendly=False,
                spice_level=3,
                allergens=[],
                price=Decimal("341.00"),
                prep_minutes=25,
                rating=4.7,
            ),
            Dish(
                id="D0479",
                restaurant_id="R020",
                name="Hyderabadi Veg Biryani",
                veg_type="veg",
                jain_friendly=False,
                spice_level=2,
                allergens=["cashew"],
                price=Decimal("260.00"),
                prep_minutes=20,
                rating=4.4,
            ),
            Dish(
                id="D0480",
                restaurant_id="R020",
                name="Jain Paneer Biryani",
                veg_type="veg",
                jain_friendly=True,
                spice_level=1,
                allergens=["dairy"],
                price=Decimal("290.00"),
                prep_minutes=20,
                rating=4.5,
            ),
            Dish(
                id="D0481",
                restaurant_id="R020",
                name="Peanut Chicken Biryani",
                veg_type="nonveg",
                jain_friendly=False,
                spice_level=3,
                allergens=["peanut"],
                price=Decimal("310.00"),
                prep_minutes=25,
                rating=4.3,
            ),
            Dish(
                id="D0083",
                restaurant_id="R004",
                name="Hyderabadi Chicken Biryani (Combo)",
                veg_type="nonveg",
                jain_friendly=False,
                spice_level=3,
                allergens=[],
                price=Decimal("343.00"),
                prep_minutes=25,
                rating=4.8,
            ),
            Dish(
                id="D0999",
                restaurant_id="R099",
                name="Hyderabadi Chicken Biryani",
                veg_type="nonveg",
                jain_friendly=False,
                spice_level=3,
                allergens=[],
                price=Decimal("250.00"),
                prep_minutes=20,
                rating=4.2,
            ),
        ])
        await db.commit()

        env = {
            "nonveg_id": nonveg_user.id,
            "veg_id": veg_user.id,
            "jain_id": jain_user.id,
            "peanut_id": peanut_user.id,
        }

    with patch.object(dish_tools, "AsyncSessionLocal", session_factory):
        yield env

    await engine.dispose()


async def _call_search_dishes(user_id: int, args: dict[str, Any]) -> dict[str, Any]:
    ctx = _current_user_id.set(user_id)
    try:
        async with open_mcp_adapter(client=Client(mcp)) as adapter:
            tools = {t.name: t for t in await discover_mcp_tools(adapter)}
            assert "search_dishes" in tools
            raw = await tools["search_dishes"].ainvoke(args)
            return _parse_tool_json(raw)
    finally:
        _current_user_id.reset(ctx)


@pytest.mark.asyncio
async def test_exact_dish_matching_and_city_filtering_returns_green_house_20(dish_search_env):
    res = await _call_search_dishes(
        dish_search_env["nonveg_id"],
        {"dish_name": "Hyderabadi Chicken Biryani", "city": "Mumbai"},
    )
    assert res["success"] is True
    assert res["pagination"]["total"] == 1
    dish = res["dishes"][0]
    assert dish["id"] == "D0478"
    assert dish["name"] == "Hyderabadi Chicken Biryani"
    assert dish["restaurant"]["id"] == "R020"
    assert dish["restaurant"]["name"] == "Green House 20"
    assert dish["restaurant"]["city"] == "Mumbai"
    assert dish["restaurant"]["is_open"] is True
    assert dish["restaurant"]["rating"] == 4.6


@pytest.mark.asyncio
async def test_partial_dish_matching_and_price_restaurant_filters(dish_search_env):
    # Partial match across Mumbai open dishes for nonveg user
    partial = await _call_search_dishes(
        dish_search_env["nonveg_id"],
        {"dish_name": "Biryani", "city": "mumbai"},
    )
    assert partial["success"] is True
    names = {d["name"] for d in partial["dishes"]}
    assert "Hyderabadi Chicken Biryani" in names
    assert "Hyderabadi Veg Biryani" in names
    assert "Jain Paneer Biryani" in names

    # Price filter narrows to <= 300
    budget = await _call_search_dishes(
        dish_search_env["nonveg_id"],
        {"dish_name": "Biryani", "city": "Mumbai", "max_price": 300},
    )
    assert all(Decimal(d["price"]) <= Decimal("300") for d in budget["dishes"])
    assert "Hyderabadi Chicken Biryani" not in {d["name"] for d in budget["dishes"]}

    # Restaurant filter targets Hyderabad restaurant R004
    by_rest = await _call_search_dishes(
        dish_search_env["nonveg_id"],
        {"dish_name": "Hyderabadi Chicken Biryani", "restaurant_id": "R004"},
    )
    assert len(by_rest["dishes"]) == 1
    assert by_rest["dishes"][0]["restaurant"]["id"] == "R004"


@pytest.mark.asyncio
async def test_unavailable_dish_returns_empty_results(dish_search_env):
    res = await _call_search_dishes(
        dish_search_env["nonveg_id"],
        {"dish_name": "Sushi Dragon Roll", "city": "Mumbai"},
    )
    assert res["success"] is True
    assert res["dishes"] == []
    assert res["pagination"]["total"] == 0


@pytest.mark.asyncio
async def test_dietary_and_allergen_restrictions_enforced_from_auth_user(dish_search_env):
    # Veg user must not see Hyderabadi Chicken Biryani
    veg_res = await _call_search_dishes(
        dish_search_env["veg_id"],
        {"dish_name": "Biryani", "city": "Mumbai"},
    )
    assert veg_res["success"] is True
    assert all(d["veg_type"] == "veg" for d in veg_res["dishes"])
    assert "Hyderabadi Chicken Biryani" not in {d["name"] for d in veg_res["dishes"]}

    # Jain user only sees Jain-friendly dishes
    jain_res = await _call_search_dishes(
        dish_search_env["jain_id"],
        {"dish_name": "Biryani", "city": "Mumbai"},
    )
    assert jain_res["success"] is True
    assert [d["name"] for d in jain_res["dishes"]] == ["Jain Paneer Biryani"]

    # Peanut-allergic user never sees Peanut Chicken Biryani, even if user_id is injected
    peanut_res = await _call_search_dishes(
        dish_search_env["peanut_id"],
        {
            "dish_name": "Biryani",
            "city": "Mumbai",
            "user_id": dish_search_env["nonveg_id"],
        },
    )
    assert peanut_res["success"] is True
    assert "Peanut Chicken Biryani" not in {d["name"] for d in peanut_res["dishes"]}
    assert "Hyderabadi Chicken Biryani" in {d["name"] for d in peanut_res["dishes"]}


@pytest.mark.asyncio
async def test_spice_level_prep_time_cuisine_and_diet_only_search(dish_search_env):
    # Spicy (> 2) + max_prep_minutes=20 in Mumbai for nonveg user:
    # D0478 has spice_level=3, prep_minutes=25 -> excluded by prep_minutes=20.
    # Let's check with max_prep_minutes=25 -> includes D0478 (spice=3, prep=25).
    spicy_25 = await _call_search_dishes(
        dish_search_env["nonveg_id"],
        {
            "city": "Mumbai",
            "min_spice_level": 3,
            "max_prep_minutes": 25,
            "max_price": 350,
        },
    )
    assert spicy_25["success"] is True
    assert all(d["spice_level"] >= 3 and d["prep_minutes"] <= 25 for d in spicy_25["dishes"])
    assert "Hyderabadi Chicken Biryani" in {d["name"] for d in spicy_25["dishes"]}

    spicy_20 = await _call_search_dishes(
        dish_search_env["nonveg_id"],
        {
            "city": "Mumbai",
            "min_spice_level": 3,
            "max_prep_minutes": 20,
        },
    )
    assert spicy_20["success"] is True
    assert "Hyderabadi Chicken Biryani" not in {d["name"] for d in spicy_20["dishes"]}

    # Light (max_spice_level=2) Jain search without dish_name ("light jain lunch")
    light_jain = await _call_search_dishes(
        dish_search_env["jain_id"],
        {
            "city": "Mumbai",
            "max_spice_level": 2,
        },
    )
    assert light_jain["success"] is True
    assert [d["name"] for d in light_jain["dishes"]] == ["Jain Paneer Biryani"]

    # Cuisine filter
    mughlai = await _call_search_dishes(
        dish_search_env["veg_id"],
        {
            "city": "Mumbai",
            "cuisine": "mughlai",
        },
    )
    assert mughlai["success"] is True
    assert len(mughlai["dishes"]) == 2
    assert all(d["veg_type"] == "veg" for d in mughlai["dishes"])

    # Invalid spice_level rejected cleanly
    bad_spice = await _call_search_dishes(
        dish_search_env["veg_id"],
        {"min_spice_level": 6},
    )
    assert bad_spice["success"] is False
