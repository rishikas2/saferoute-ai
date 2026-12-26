import asyncio
import json
import math

import httpx

from sqlalchemy import text

from app.core.config import get_settings
from app.core.database import get_engine


MAX_BATCH_SIZE = 25
MAX_SNAP_RADIUS = 1000


class ORSResponseError(RuntimeError):
    pass


def valid_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def validate_coordinate(coordinate):

    if (
        not isinstance(coordinate, (list, tuple))
        or len(coordinate) != 2
    ):
        raise ValueError("Expected longitude and latitude.")

    lon, lat = coordinate

    if (
        not valid_number(lon)
        or not valid_number(lat)
        or not -180 <= lon <= 180
        or not -90 <= lat <= 90
    ):
        raise ValueError("Invalid geographical coordinate.")

    return [float(lon), float(lat)]


def validate_measurement(value):

    if value is None:
        return None

    if not valid_number(value) or value < 0:
        raise ORSResponseError(
            "Invalid measurement from routing provider."
        )

    return float(value)


async def _post(endpoint, payload):

    settings = get_settings()

    if not settings.ors_api_key:
        raise RuntimeError("ORS API key is not configured.")

    api_key = settings.ors_api_key.get_secret_value()

    if not api_key.strip():
        raise RuntimeError("ORS API key is empty.")

    base_url = str(settings.ors_url).rsplit(
        "/directions/", 1
    )[0].rstrip("/")

    headers = {
        "Authorization": api_key,
        "Content-Type": "application/json"
    }

    async with httpx.AsyncClient(
        timeout=settings.ors_timeout
    ) as client:

        response = await client.post(
            f"{base_url}/{endpoint}",
            headers=headers,
            json=payload
        )

        response.raise_for_status()

        try:
            data = response.json()
        except ValueError as exc:
            raise ORSResponseError(
                "Invalid JSON from routing provider."
            ) from exc

        if not isinstance(data, dict):
            raise ORSResponseError(
                "Invalid routing provider response."
            )

        return data


async def get_walking_matrix(origin, destinations):

    origin = validate_coordinate(origin)

    if not 1 <= len(destinations) <= MAX_BATCH_SIZE:
        raise ValueError(
            "Provide between 1 and 25 destinations."
        )

    destinations = [
        validate_coordinate(point)
        for point in destinations
    ]

    data = await _post(
        "matrix/foot-walking",
        {
            "locations": [origin, *destinations],
            "sources": [0],
            "destinations": list(
                range(1, len(destinations) + 1)
            ),
            "metrics": ["distance", "duration"],
            "units": "m"
        }
    )

    distances = data.get("distances")
    durations = data.get("durations")

    for matrix in (distances, durations):

        if (
            not isinstance(matrix, list)
            or len(matrix) != 1
            or not isinstance(matrix[0], list)
            or len(matrix[0]) != len(destinations)
        ):
            raise ORSResponseError(
                "Invalid routing matrix dimensions."
            )

    results = []

    for index, destination in enumerate(destinations):

        distance = validate_measurement(
            distances[0][index]
        )

        duration = validate_measurement(
            durations[0][index]
        )

        reachable = (
            distance is not None
            and duration is not None
        )

        results.append({
            "index": index,
            "destination": destination,
            "reachable": reachable,
            "distance_m": distance,
            "duration_seconds": duration
        })

    return results


def rank_reachable_destinations(results):

    reachable = [
        result
        for result in results
        if result["reachable"]
    ]

    return sorted(
        reachable,
        key=lambda result: (
            result["duration_seconds"],
            result["distance_m"],
            result["index"]
        )
    )


async def snap_walking_locations(
    locations,
    radius=150
):

    if not 1 <= len(locations) <= MAX_BATCH_SIZE:
        raise ValueError(
            "Provide between 1 and 25 locations."
        )

    if (
        not valid_number(radius)
        or not 0 < radius <= MAX_SNAP_RADIUS
    ):
        raise ValueError("Invalid snapping radius.")

    locations = [
        validate_coordinate(point)
        for point in locations
    ]

    data = await _post(
        "snap/foot-walking/json",
        {
            "locations": locations,
            "radius": radius
        }
    )

    matched_locations = data.get("locations")

    if (
        not isinstance(matched_locations, list)
        or len(matched_locations) != len(locations)
    ):
        raise ORSResponseError(
            "Invalid snapping response."
        )

    results = []

    for index, item in enumerate(matched_locations):

        if item is None:
            results.append({
                "index": index,
                "original": locations[index],
                "matched": False,
                "location": None,
                "snapped_distance_m": None,
                "road_name": None
            })
            continue

        if not isinstance(item, dict):
            raise ORSResponseError(
                "Invalid snapped location."
            )

        snapped = validate_coordinate(
            item.get("location")
        )

        distance = validate_measurement(
            item.get("snapped_distance")
        )

        if distance is None or distance > radius + 0.1:
            raise ORSResponseError(
                "Invalid snapped distance."
            )

        results.append({
            "index": index,
            "original": locations[index],
            "matched": True,
            "location": snapped,
            "snapped_distance_m": distance,
            "road_name": item.get("name")
        })

    return results


def validate_polygon_geometry(polygon):

    if not isinstance(polygon, dict):
        raise ValueError("Invalid avoidance geometry.")

    geometry_type = polygon.get("type")
    coordinates = polygon.get("coordinates")

    if geometry_type == "Polygon":
        polygons = [coordinates]
    elif geometry_type == "MultiPolygon":
        polygons = coordinates
    else:
        raise ValueError(
            "Polygon or MultiPolygon required."
        )

    if not isinstance(polygons, list) or not polygons:
        raise ValueError("Empty avoidance geometry.")

    vertex_count = 0

    for rings in polygons:

        if not isinstance(rings, list) or not rings:
            raise ValueError("Invalid polygon rings.")

        for ring in rings:

            if not isinstance(ring, list) or len(ring) < 4:
                raise ValueError("Invalid polygon boundary.")

            for coordinate in ring:
                validate_coordinate(coordinate)
                vertex_count += 1

            if list(ring[0]) != list(ring[-1]):
                raise ValueError("Polygon ring must be closed.")

    if vertex_count > 1000:
        raise ValueError("Avoidance geometry is too complex.")

    geometry = {
        "type": geometry_type,
        "coordinates": coordinates
    }

    with get_engine().connect() as connection:

        valid = connection.execute(
            text("""
                SELECT ST_IsValid(g)
                       AND NOT ST_IsEmpty(g)
                FROM (
                    SELECT ST_SetSRID(
                        ST_GeomFromGeoJSON(
                            CAST(:polygon AS text)
                        ),
                        4326
                    ) AS g
                ) AS geometries
            """),
            {"polygon": json.dumps(geometry)}
        ).scalar_one()

    if not valid:
        raise ValueError(
            "PostGIS rejected the avoidance geometry."
        )

    return geometry


def route_intersects_polygon(route_geometry, polygon):

    with get_engine().connect() as connection:

        return connection.execute(
            text("""
                SELECT ST_Intersects(
                    ST_SetSRID(
                        ST_GeomFromGeoJSON(
                            CAST(:route AS text)
                        ),
                        4326
                    ),
                    ST_SetSRID(
                        ST_GeomFromGeoJSON(
                            CAST(:polygon AS text)
                        ),
                        4326
                    )
                )
            """),
            {
                "route": json.dumps(route_geometry),
                "polygon": json.dumps(polygon)
            }
        ).scalar_one()


async def generate_hazard_avoiding_routes(
    origin,
    destination,
    polygon
):

    origin = validate_coordinate(origin)
    destination = validate_coordinate(destination)

    if origin == destination:
        raise ValueError(
            "Origin and destination must differ."
        )

    polygon = await asyncio.to_thread(
        validate_polygon_geometry,
        polygon
    )

    data = await _post(
        "directions/foot-walking/geojson",
        {
            "coordinates": [origin, destination],
            "instructions": False,
            "options": {
                "avoid_polygons": polygon
            }
        }
    )

    features = data.get("features")

    if not isinstance(features, list):
        raise ORSResponseError(
            "Invalid hazard-aware routing response."
        )

    routes = []

    for feature in features:

        geometry = feature["geometry"]

        if geometry.get("type") != "LineString":
            raise ORSResponseError(
                "Invalid route geometry."
            )

        coordinates = geometry.get("coordinates", [])

        if len(coordinates) < 2:
            raise ORSResponseError(
                "Insufficient route coordinates."
            )

        geometry = {
            "type": "LineString",
            "coordinates": [
                validate_coordinate(point[:2])
                for point in coordinates
            ]
        }

        intersects = await asyncio.to_thread(
            route_intersects_polygon,
            geometry,
            polygon
        )

        if intersects:
            continue

        summary = feature["properties"]["summary"]

        distance = validate_measurement(
            summary["distance"]
        )

        duration = validate_measurement(
            summary["duration"]
        )

        if distance is None or duration is None:
            raise ORSResponseError(
                "Missing route measurements."
            )

        routes.append({
            "id": len(routes) + 1,
            "distance_m": distance,
            "distance_km": round(distance / 1000, 2),
            "duration_seconds": duration,
            "duration_minutes": round(duration / 60, 1),
            "geometry": geometry,
            "provider": "OpenRouteService",
            "avoidance_verified": True
        })

    return routes
