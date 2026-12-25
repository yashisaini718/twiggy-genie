import asyncio

from app.services.geocoding_routing_service import (
    get_route,
    RoutingError,
)


async def main():

    # Origin: Hazratganj, Lucknow (approximate)
    origin_latitude = 26.8500
    origin_longitude = 80.9462

    # Destination: Indira Nagar, Lucknow (approximate)
    destination_latitude = 26.8750
    destination_longitude = 80.9900

    print("\nCalculating route...\n")

    try:
        route = await get_route(
            origin_latitude=origin_latitude,
            origin_longitude=origin_longitude,
            destination_latitude=destination_latitude,
            destination_longitude=destination_longitude,
        )

        print("Routing successful!")
        print("--------------------")
        print("Distance:", route.distance_km, "km")
        print("Travel time:", route.duration_minutes, "minutes")
        print("Raw distance:", route.distance_meters, "meters")
        print("Raw duration:", route.duration_seconds, "seconds")

    except RoutingError as exc:
        print("Routing failed!")
        print("Error:", exc)

    except Exception as exc:
        print("Unexpected error:", type(exc).__name__, exc)


if __name__ == "__main__":
    asyncio.run(main())