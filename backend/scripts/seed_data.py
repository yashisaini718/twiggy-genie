
import json
import asyncio

from pathlib import Path
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

# Import models so SQLAlchemy registers them
from app.models import Restaurant, Dish

# Import your async session factory
from app.db.database import AsyncSessionLocal

from sqlalchemy.dialects.postgresql import insert as pg_insert


# --------------------------------------------------
# 1. Dataset paths
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data" / "raw"

RESTAURANTS_FILE = DATA_DIR / "restaurants.json"
DISHES_FILE = DATA_DIR / "dishes.json"

BATCH_SIZE = 300


# --------------------------------------------------
# 2. Read JSON files
# --------------------------------------------------

def load_json(file_path: Path) -> list[dict]:

    if not file_path.exists():
        raise FileNotFoundError(
            f"Dataset file not found: {file_path}"
        )

    with file_path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, list):
        raise ValueError(
            f"Expected a JSON list in {file_path.name}"
        )

    return data


# --------------------------------------------------
# 3. Validate and prepare restaurant data
# --------------------------------------------------

def prepare_restaurants(data: list[dict]) -> list[dict]:

    required_fields = {
        "id",
        "name",
        "city",
        "cuisine",
        "description",
        "lat",
        "lng",
        "rating",
        "open_hours",
        "is_open",
        "price_band",
    }

    prepared = []
    seen_ids = set()

    for index, restaurant in enumerate(data):

        missing = required_fields - restaurant.keys()

        if missing:
            raise ValueError(
                f"Restaurant at index {index} "
                f"is missing fields: {missing}"
            )

        if restaurant["id"] in seen_ids:
            raise ValueError(
                f"Duplicate restaurant ID: {restaurant['id']}"
            )

        seen_ids.add(restaurant["id"])

        prepared.append({
            "id": restaurant["id"],
            "name": restaurant["name"],
            "city": restaurant["city"],
            "cuisine": restaurant["cuisine"],
            "description": restaurant["description"],
            "lat": float(restaurant["lat"]),
            "lng": float(restaurant["lng"]),
            "rating": float(restaurant["rating"]),
            "open_hours": restaurant["open_hours"],
            "is_open": restaurant["is_open"],
            "price_band": int(restaurant["price_band"]),
        })

    return prepared


# --------------------------------------------------
# 4. Validate and prepare dish data
# --------------------------------------------------

def prepare_dishes(data: list[dict]) -> list[dict]:

    required_fields = {
        "id",
        "restaurant_id",
        "name",
        "veg_type",
        "jain_friendly",
        "spice_level",
        "allergens",
        "price",
        "prep_minutes",
        "rating",
    }

    prepared = []
    seen_ids = set()

    for index, dish in enumerate(data):

        missing = required_fields - dish.keys()

        if missing:
            raise ValueError(
                f"Dish at index {index} "
                f"is missing fields: {missing}"
            )

        if dish["id"] in seen_ids:
            raise ValueError(
                f"Duplicate dish ID: {dish['id']}"
            )

        if dish["veg_type"] not in {"veg", "egg", "nonveg"}:
            raise ValueError(
                f"Invalid veg_type for {dish['id']}"
            )

        if not isinstance(dish["allergens"], list):
            raise ValueError(
                f"Allergens must be a list for {dish['id']}"
            )

        if not 0 <= int(dish["spice_level"]) <= 5:
            raise ValueError(
                f"Invalid spice level for {dish['id']}"
            )

        if Decimal(str(dish["price"])) < 0:
            raise ValueError(
                f"Negative price for {dish['id']}"
            )

        if int(dish["prep_minutes"]) < 0:
            raise ValueError(
                f"Invalid prep time for {dish['id']}"
            )

        seen_ids.add(dish["id"])

        prepared.append({
            "id": dish["id"],
            "restaurant_id": dish["restaurant_id"],
            "name": dish["name"],
            "veg_type": dish["veg_type"],
            "jain_friendly": dish["jain_friendly"],
            "spice_level": int(dish["spice_level"]),
            "allergens": dish["allergens"],
            "price": Decimal(str(dish["price"])),
            "prep_minutes": int(dish["prep_minutes"]),
            "rating": float(dish["rating"]),
        })

    return prepared


# --------------------------------------------------
# 5. SQLite upsert helper
# --------------------------------------------------

async def upsert_records(
    session,
    model,
    records: list[dict],
    primary_key: str,
):

    if not records:
        return

    for start in range(0, len(records), BATCH_SIZE):

        batch = records[start:start + BATCH_SIZE]

        statement = pg_insert(model).values(batch)

        update_columns = {
            column.name: statement.excluded[column.name]
            for column in model.__table__.columns
            if column.name != primary_key
        }

        statement = statement.on_conflict_do_update(
            index_elements=[primary_key],
            set_=update_columns
        )

        await session.execute(statement)


# --------------------------------------------------
# 6. Main seeding function
# --------------------------------------------------

async def seed_database():

    print("Loading dataset...")

    restaurants_data = load_json(RESTAURANTS_FILE)
    dishes_data = load_json(DISHES_FILE)

    print(f"Found {len(restaurants_data)} restaurants")
    print(f"Found {len(dishes_data)} dishes")

    restaurants = prepare_restaurants(restaurants_data)
    dishes = prepare_dishes(dishes_data)

    restaurant_ids = {
        restaurant["id"]
        for restaurant in restaurants
    }

    for dish in dishes:
        if dish["restaurant_id"] not in restaurant_ids:
            raise ValueError(
                f"Dish {dish['id']} references unknown "
                f"restaurant {dish['restaurant_id']}"
            )

    print("Dataset validation successful.")

    async with AsyncSessionLocal() as session:

        # One transaction: both datasets succeed or roll back
        async with session.begin():

            print("Seeding restaurants...")

            await upsert_records(
                session,
                Restaurant,
                restaurants,
                "id"
            )

            print("Restaurants inserted/updated.")

            print("Seeding dishes...")

            await upsert_records(
                session,
                Dish,
                dishes,
                "id"
            )

            print("Dishes inserted/updated.")

        # Transaction has committed successfully

        restaurant_count = await session.scalar(
            select(func.count()).select_from(Restaurant)
        )

        dish_count = await session.scalar(
            select(func.count()).select_from(Dish)
        )

        print("\nSeeding completed successfully!")
        print(f"Total restaurants in DB: {restaurant_count}")
        print(f"Total dishes in DB: {dish_count}")


# --------------------------------------------------
# 7. Entry point
# --------------------------------------------------

if __name__ == "__main__":

    try:
        asyncio.run(seed_database())

    except Exception as error:
        print(f"\nSeeding failed: {error}")
        raise
