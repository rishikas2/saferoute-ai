import httpx

from app.core.config import get_settings


async def generate_ors_walking_routes(
    start_latitude: float,
    start_longitude: float,
    end_latitude: float,
    end_longitude: float
) -> list[dict]:

    settings = get_settings()

    if settings.ors_api_key is None:
        raise RuntimeError(
            "Routing API key is not configured."
        )

    api_key = settings.ors_api_key.get_secret_value().strip()

    if not api_key:
        raise RuntimeError(
            "Routing API key is not configured."
        )

    headers = {
        "Authorization": api_key,
        "Content-Type": "application/json",
        "Accept": "application/geo+json"
    }

    payload = {
        "coordinates": [
            [start_longitude, start_latitude],
            [end_longitude, end_latitude]
        ],
        "instructions": False,
        "alternative_routes": {
            "target_count": settings.ors_alternative_count,
            "weight_factor": settings.ors_weight_factor,
            "share_factor": settings.ors_share_factor
        }
    }

    async with httpx.AsyncClient(
        timeout=settings.ors_timeout
    ) as client:

        response = await client.post(
            str(settings.ors_url),
            headers=headers,
            json=payload
        )

        response.raise_for_status()

        data = response.json()

    routes = []

    for index, feature in enumerate(data.get("features", [])):

        summary = feature["properties"]["summary"]

        distance_m = summary["distance"]

        duration_seconds = summary["duration"]

        routes.append({
            "id": index + 1,
            "distance_m": distance_m,
            "distance_km": round(distance_m / 1000, 2),
            "duration_seconds": duration_seconds,
            "duration_minutes": round(
                duration_seconds / 60, 1
            ),
            "geometry": feature["geometry"]
        })

    return routes
