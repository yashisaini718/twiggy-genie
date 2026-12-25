import asyncio

from app.services.geocoding_routing_service import (
    geocode_address,
    GeocodingError,
    get_route,
    RoutingError,
)


async def main():

    # Try a recognizable locality instead of a house number.
    address = "Indira Nagar, Lucknow, Uttar Pradesh, India"

    print(f"\nGeocoding address: {address}\n")

    try:
        result = await geocode_address(address)

        print("Geocoding successful!")
        print("----------------------")
        print("Latitude:", result.latitude)
        print("Longitude:", result.longitude)
        print("Display name:", result.display_name)

    except GeocodingError as exc:
        print("Geocoding failed!")
        print("Error:", exc)

    except Exception as exc:
        print("Unexpected error:", type(exc).__name__, exc)


if __name__ == "__main__":
    asyncio.run(main())