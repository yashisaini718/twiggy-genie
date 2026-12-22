
import pytest
import pytest_asyncio

from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
    AsyncSession,
)
from sqlalchemy.pool import StaticPool

from app.main import app
from app.db.base import Base
from app.db.database import get_db
from app.models.restaurant import Restaurant
from app.models.dish import Dish


# --------------------------------------------------
# 1. TEST DATABASE
# --------------------------------------------------

@pytest_asyncio.fixture
async def test_engine():
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    yield engine

    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(test_engine):
    TestingSessionLocal = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async with TestingSessionLocal() as session:
        yield session


# --------------------------------------------------
# 2. OVERRIDE DATABASE DEPENDENCY
# --------------------------------------------------

@pytest_asyncio.fixture
async def client(db_session):

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test"
    ) as test_client:
        yield test_client

    app.dependency_overrides.clear()


# --------------------------------------------------
# 3. SAMPLE TEST DATA
# --------------------------------------------------

@pytest_asyncio.fixture
async def seeded_client(client, db_session):

    restaurant1 = Restaurant(
        id="R001",
        name="Test South Indian",
        city="Bengaluru",
        cuisine="South Indian",
        description="South Indian food",
        lat=12.97,
        lng=77.59,
        rating=4.5,
        open_hours="10:00-23:00",
        is_open=True,
        price_band=2,
    )

    restaurant2 = Restaurant(
        id="R002",
        name="Test Chinese",
        city="Mumbai",
        cuisine="Chinese",
        description="Chinese food",
        lat=19.07,
        lng=72.87,
        rating=3.8,
        open_hours="11:00-22:00",
        is_open=False,
        price_band=3,
    )

    dishes = [
        Dish(
            id="D0001",
            restaurant_id="R001",
            name="Masala Dosa",
            veg_type="veg",
            jain_friendly=True,
            spice_level=2,
            allergens=[],
            price=150,
            prep_minutes=15,
            rating=4.5,
        ),
        Dish(
            id="D0002",
            restaurant_id="R001",
            name="Chicken Biryani",
            veg_type="nonveg",
            jain_friendly=False,
            spice_level=4,
            allergens=[],
            price=250,
            prep_minutes=25,
            rating=4.7,
        ),
        Dish(
            id="D0003",
            restaurant_id="R002",
            name="Veg Fried Rice",
            veg_type="veg",
            jain_friendly=True,
            spice_level=1,
            allergens=["soy"],
            price=180,
            prep_minutes=20,
            rating=4.0,
        ),
    ]

    db_session.add_all([restaurant1, restaurant2, *dishes])

    await db_session.commit()

    return client


# ==================================================
# 4. RESTAURANT ROUTE TESTS
# ==================================================


# GET /api/restaurants

@pytest.mark.asyncio
async def test_get_restaurants(seeded_client):

    response = await seeded_client.get("/api/restaurants")

    assert response.status_code == 200

    data = response.json()

    assert "items" in data
    assert "total" in data
    assert "page" in data
    assert data["total"] == 2
    assert len(data["items"]) == 2


@pytest.mark.asyncio
async def test_restaurant_pagination(seeded_client):

    response = await seeded_client.get(
        "/api/restaurants?page=1&per_page=1"
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data["items"]) == 1
    assert data["total"] == 2
    assert data["page"] == 1
    assert data["per_page"] == 1


@pytest.mark.asyncio
async def test_restaurant_city_filter(seeded_client):

    response = await seeded_client.get(
        "/api/restaurants?city=Bengaluru"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["items"][0]["city"] == "Bengaluru"


@pytest.mark.asyncio
async def test_restaurant_cuisine_filter(seeded_client):

    response = await seeded_client.get(
        "/api/restaurants?cuisine=Chinese"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["items"][0]["cuisine"] == "Chinese"


@pytest.mark.asyncio
async def test_restaurant_open_filter(seeded_client):

    response = await seeded_client.get(
        "/api/restaurants?is_open=true"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["items"][0]["is_open"] is True


# GET /api/restaurants/{restaurant_id}

@pytest.mark.asyncio
async def test_get_restaurant_by_id(seeded_client):

    response = await seeded_client.get(
        "/api/restaurants/R001"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == "R001"
    assert data["name"] == "Test South Indian"
    assert data["city"] == "Bengaluru"


@pytest.mark.asyncio
async def test_restaurant_not_found(seeded_client):

    response = await seeded_client.get(
        "/api/restaurants/R999"
    )

    assert response.status_code == 404


# GET /api/restaurants/{restaurant_id}/menu

@pytest.mark.asyncio
async def test_get_restaurant_menu(seeded_client):

    response = await seeded_client.get(
        "/api/restaurants/R001/menu"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 2
    assert len(data["items"]) == 2

    for dish in data["items"]:
        assert dish["restaurant_id"] == "R001"


@pytest.mark.asyncio
async def test_restaurant_menu_veg_filter(seeded_client):

    response = await seeded_client.get(
        "/api/restaurants/R001/menu?veg_type=veg"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["items"][0]["veg_type"] == "veg"


@pytest.mark.asyncio
async def test_restaurant_menu_jain_filter(seeded_client):

    response = await seeded_client.get(
        "/api/restaurants/R001/menu?jain_friendly=true"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["items"][0]["jain_friendly"] is True


@pytest.mark.asyncio
async def test_menu_restaurant_not_found(seeded_client):

    response = await seeded_client.get(
        "/api/restaurants/R999/menu"
    )

    assert response.status_code == 404


# ==================================================
# 5. DISH ROUTE TESTS
# ==================================================


# GET /api/dishes

@pytest.mark.asyncio
async def test_get_dishes(seeded_client):

    response = await seeded_client.get("/api/dishes")

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 3
    assert len(data["items"]) == 3


@pytest.mark.asyncio
async def test_dish_veg_filter(seeded_client):

    response = await seeded_client.get(
        "/api/dishes?veg_type=veg"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 2

    for dish in data["items"]:
        assert dish["veg_type"] == "veg"


@pytest.mark.asyncio
async def test_dish_restaurant_filter(seeded_client):

    response = await seeded_client.get(
        "/api/dishes?restaurant_id=R001"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 2

    for dish in data["items"]:
        assert dish["restaurant_id"] == "R001"


@pytest.mark.asyncio
async def test_dish_price_filter(seeded_client):

    response = await seeded_client.get(
        "/api/dishes?max_price=200"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 2

    for dish in data["items"]:
        assert dish["price"] <= 200


@pytest.mark.asyncio
async def test_dish_search(seeded_client):

    response = await seeded_client.get(
        "/api/dishes?search=Dosa"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert "Dosa" in data["items"][0]["name"]


@pytest.mark.asyncio
async def test_dish_jain_filter(seeded_client):

    response = await seeded_client.get(
        "/api/dishes?jain_friendly=true"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 2

    for dish in data["items"]:
        assert dish["jain_friendly"] is True


# GET /api/dishes/{dish_id}

@pytest.mark.asyncio
async def test_get_dish_by_id(seeded_client):

    response = await seeded_client.get(
        "/api/dishes/D0001"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == "D0001"
    assert data["name"] == "Masala Dosa"
    assert data["veg_type"] == "veg"


@pytest.mark.asyncio
async def test_dish_not_found(seeded_client):

    response = await seeded_client.get(
        "/api/dishes/D9999"
    )

    assert response.status_code == 404


# ==================================================
# 6. INVALID QUERY PARAMETER TESTS
# ==================================================


@pytest.mark.asyncio
async def test_invalid_page_number(seeded_client):

    response = await seeded_client.get(
        "/api/restaurants?page=0"
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_invalid_page_size(seeded_client):

    response = await seeded_client.get(
        "/api/dishes?per_page=0"
    )

    assert response.status_code == 422
