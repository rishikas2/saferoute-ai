import math

from app.services.overpass_service import (
    overpass_service
)


FACILITY_CATEGORIES = {
    "hospital": "Hospital",
    "police": "Police Station",
    "pharmacy": "Pharmacy"
}

SEARCH_HALF_WIDTH_DEGREES = 0.015


def valid_coordinate(lat, lon):

    return (
        isinstance(lat, (int, float))
        and isinstance(lon, (int, float))
        and not isinstance(lat, bool)
        and not isinstance(lon, bool)
        and math.isfinite(lat)
        and math.isfinite(lon)
        and -90 <= lat <= 90
        and -180 <= lon <= 180
    )


def build_search_bounds(lat, lon):

    if not valid_coordinate(lat, lon):
        raise ValueError("Invalid search coordinates.")

    center_lat = round(lat, 2)
    center_lon = round(lon, 2)

    offset = SEARCH_HALF_WIDTH_DEGREES

    return (
        round(max(-90, center_lat - offset), 6),
        round(max(-180, center_lon - offset), 6),
        round(min(90, center_lat + offset), 6),
        round(min(180, center_lon + offset), 6)
    )


def build_facility_query(bounds):

    bbox = ",".join(str(value) for value in bounds)

    return f"""
[out:json][timeout:25];
(
    nwr["amenity"~"^(hospital|police|pharmacy)$"]({bbox});
    nwr["healthcare"~"^(hospital|pharmacy)$"]({bbox});
);
out center;
""".strip()


def parse_facilities(elements):

    facilities = []
    seen = set()

    for element in elements:

        if not isinstance(element, dict):
            continue

        tags = element.get("tags", {})

        if not isinstance(tags, dict):
            continue

        category = tags.get("amenity")

        if category not in FACILITY_CATEGORIES:
            category = tags.get("healthcare")

        if category not in FACILITY_CATEGORIES:
            continue

        osm_type = element.get("type")
        osm_id = element.get("id")

        if osm_type not in ("node", "way", "relation"):
            continue

        if type(osm_id) is not int or osm_id <= 0:
            continue

        identifier = f"{osm_type}/{osm_id}"

        if identifier in seen:
            continue

        if osm_type == "node":
            lat = element.get("lat")
            lon = element.get("lon")
        else:
            center = element.get("center", {})

            if not isinstance(center, dict):
                continue

            lat = center.get("lat")
            lon = center.get("lon")

        if not valid_coordinate(lat, lon):
            continue

        name = tags.get("name:en") or tags.get("name")

        facilities.append({
            "id": identifier,
            "category": category,
            "name": name or (
                "Unnamed " + FACILITY_CATEGORIES[category]
            ),
            "latitude": lat,
            "longitude": lon,
            "coordinate_type": (
                "mapped_point"
                if osm_type == "node"
                else "approximate_center"
            ),
            "phone": (
                tags.get("contact:phone")
                or tags.get("phone")
            ),
            "opening_hours": tags.get("opening_hours"),
            "emergency": tags.get("emergency"),
            "source": "OpenStreetMap",
            "availability_verified": False
        })

        seen.add(identifier)

    return sorted(
        facilities,
        key=lambda item: (
            item["category"],
            item["name"].casefold(),
            item["id"]
        )
    )


async def discover_facilities(lat, lon):

    bounds = build_search_bounds(lat, lon)
    query = build_facility_query(bounds)

    data = await overpass_service.query(query)

    facilities = parse_facilities(data["elements"])

    metadata = data.get("osm3s") or {}

    return {
        "count": len(facilities),
        "facilities": facilities,
        "search_bounds": list(bounds),
        "osm_data_timestamp": metadata.get(
            "timestamp_osm_base"
        ),
        "attribution": "© OpenStreetMap contributors"
    }
