
import pytest_asyncio
from decimal import Decimal

import httpx
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
    AsyncSession,
)
from sqlalchemy.pool import StaticPool

from app.main import app
from app.db.base import Base
from app.db.database import get_db
from app.core.dependencies import get_current_user

from app.models.user import User
from app.models.restaurant import Restaurant
from app.models.dish import Dish


@pytest_asyncio.fixture
async def test_client():

    # Separate in-memory database for each test
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    TestingSessionLocal = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Seed test data
    async with TestingSessionLocal() as db:

        user = User(
            email="test@example.com",
            password_hash="test-password-hash",
        )

        restaurant = Restaurant(
            id="R001",
            name="Test Restaurant",
            city="Bengaluru",
            cuisine="Indian",
            description="Test restaurant",
            lat=12.97,
            lng=77.59,
            rating=4.5,
            open_hours="10:00-23:00",
            is_open=True,
            price_band=2,
        )

        another_restaurant = Restaurant(
            id="R002",
            name="Another Restaurant",
            city="Bengaluru",
            cuisine="Chinese",
            description="Another test restaurant",
            lat=12.98,
            lng=77.60,
            rating=4.2,
            open_hours="10:00-23:00",
            is_open=True,
            price_band=2,
        )

        closed_restaurant = Restaurant(
            id="R003",
            name="Closed Restaurant",
            city="Bengaluru",
            cuisine="Indian",
            description="Closed test restaurant",
            lat=12.99,
            lng=77.61,
            rating=4.0,
            open_hours="10:00-23:00",
            is_open=False,
            price_band=2,
        )

        db.add_all([
            user,
            restaurant,
            another_restaurant,
            closed_restaurant,
        ])

        await db.flush()

        dishes = [
            Dish(
                id="D0001",
                restaurant_id="R001",
                name="Paneer Tikka",
                veg_type="veg",
                jain_friendly=True,
                spice_level=2,
                allergens=["dairy"],
                price=Decimal("250.00"),
                prep_minutes=20,
                rating=4.5,
            ),
            Dish(
                id="D0002",
                restaurant_id="R001",
                name="Butter Naan",
                veg_type="veg",
                jain_friendly=False,
                spice_level=0,
                allergens=["gluten", "dairy"],
                price=Decimal("50.00"),
                prep_minutes=10,
                rating=4.2,
            ),
            Dish(
                id="D0003",
                restaurant_id="R002",
                name="Veg Noodles",
                veg_type="veg",
                jain_friendly=False,
                spice_level=2,
                allergens=["soy"],
                price=Decimal("180.00"),
                prep_minutes=15,
                rating=4.3,
            ),
            Dish(
                id="D0004",
                restaurant_id="R003",
                name="Dal Makhani",
                veg_type="veg",
                jain_friendly=False,
                spice_level=1,
                allergens=["dairy"],
                price=Decimal("200.00"),
                prep_minutes=20,
                rating=4.1,
            ),
        ]

        db.add_all(dishes)
        await db.commit()

        user_id = user.id

    # Override database dependency
    async def override_get_db():
        async with TestingSessionLocal() as session:
            yield session

    # Override authentication dependency
    async def override_get_current_user():
        async with TestingSessionLocal() as session:
            return await session.get(User, user_id)

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = (
        override_get_current_user
    )

    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        yield client

    app.dependency_overrides.clear()
    await engine.dispose()
