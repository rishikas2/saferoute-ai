import os
from pathlib import Path

import httpx
from dotenv import load_dotenv

ENV_PATH = Path(__file__).resolve().parents[2] / ".env"

load_dotenv(ENV_PATH)

ORS_URL = (
    "https://api.heigit.org/openrouteservice"
    "/v2/directions/foot-walking/geojson"
)


async def generate_walking_routes(
    start_latitude: float,
    start_longitude: float,
    end_latitude: float,
    end_longitude: float
):
    api_key = os.getenv("ORS_API_KEY")

    if not api_key:
        raise RuntimeError("Routing API key is not configured.")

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
            "target_count": 3,
            "weight_factor": 1.6,
            "share_factor": 0.8
        }
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            ORS_URL,
            headers=headers,
            json=payload
        )

        response.raise_for_status()
        data = response.json()

    routes = []

    for index, feature in enumerate(data.get("features", [])):
        summary = feature["properties"]["summary"]

        routes.append({
            "id": index + 1,
            "distance_m": summary["distance"],
            "distance_km": round(summary["distance"] / 1000, 2),
            "duration_seconds": summary["duration"],
            "duration_minutes": round(summary["duration"] / 60, 1),
            "geometry": feature["geometry"]
        })

    return routes


