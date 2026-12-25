
import httpx
from dataclasses import dataclass


OSRM_BASE_URL = "https://router.project-osrm.org/route/v1/driving"

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"

# Replace the contact email with a real project contact email.
USER_AGENT = "TwiggyGenie/1.0 (contact: itsyashi2005@gmail.com)"


@dataclass
class Coordinates:
    latitude: float
    longitude: float
    display_name: str


class GeocodingError(Exception):
    """Raised when an address cannot be geocoded."""


async def geocode_address(address: str) -> Coordinates:
    """
    Convert a human-readable address into geographic coordinates
    using OpenStreetMap Nominatim.
    """

    address = address.strip()

    if not address:
        raise ValueError("Delivery address cannot be empty.")

    params = {
        "q": address,
        "format": "jsonv2",
        "limit": 1,
        "countrycodes": "in",
    }

    headers = {
        "User-Agent": USER_AGENT,
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                NOMINATIM_URL,
                params=params,
                headers=headers,
            )

            response.raise_for_status()
            results = response.json()

    except httpx.HTTPStatusError as exc:
        raise GeocodingError(
            f"Geocoding API returned HTTP {exc.response.status_code}."
        ) from exc

    except (httpx.RequestError, ValueError) as exc:
        raise GeocodingError(
            "Could not connect to the geocoding service."
        ) from exc

    if not results:
        raise GeocodingError(
            "Could not find coordinates for the provided address."
        )

    try:
        result = results[0]

        return Coordinates(
            latitude=float(result["lat"]),
            longitude=float(result["lon"]),
            display_name=result["display_name"],
        )

    except (KeyError, TypeError, ValueError) as exc:
        raise GeocodingError(
            "The geocoding service returned an invalid response."
        ) from exc





@dataclass
class RouteEstimate:
    distance_meters: float
    duration_seconds: float

    @property
    def distance_km(self) -> float:
        return round(self.distance_meters / 1000, 2)

    @property
    def duration_minutes(self) -> int:
        # Round up so the estimate doesn't understate travel time.
        from math import ceil
        return ceil(self.duration_seconds / 60)


class RoutingError(Exception):
    """Raised when OSRM cannot calculate a route."""


def validate_coordinates(latitude: float, longitude: float) -> None:
    if not -90 <= latitude <= 90:
        raise ValueError("Latitude must be between -90 and 90.")

    if not -180 <= longitude <= 180:
        raise ValueError("Longitude must be between -180 and 180.")


async def get_route(
    origin_latitude: float,
    origin_longitude: float,
    destination_latitude: float,
    destination_longitude: float,
) -> RouteEstimate:
    """
    Calculate road distance and estimated driving duration
    between two locations using OSRM.
    """

    validate_coordinates(origin_latitude, origin_longitude)
    validate_coordinates(destination_latitude, destination_longitude)

    # OSRM coordinate format: longitude,latitude
    coordinates = (
        f"{origin_longitude},{origin_latitude};"
        f"{destination_longitude},{destination_latitude}"
    )

    url = f"{OSRM_BASE_URL}/{coordinates}"

    params = {
        "overview": "false",
        "steps": "false",
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            data = response.json()

    except httpx.HTTPStatusError as exc:
        raise RoutingError(
            f"OSRM returned HTTP {exc.response.status_code}."
        ) from exc

    except (httpx.RequestError, ValueError) as exc:
        raise RoutingError(
            "Could not connect to the routing service."
        ) from exc

    if data.get("code") != "Ok" or not data.get("routes"):
        raise RoutingError(
            "No driving route could be found between these locations."
        )

    try:
        route = data["routes"][0]

        return RouteEstimate(
            distance_meters=float(route["distance"]),
            duration_seconds=float(route["duration"]),
        )

    except (KeyError, TypeError, ValueError) as exc:
        raise RoutingError(
            "OSRM returned an invalid route response."
        ) from exc
