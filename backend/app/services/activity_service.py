import json
import math

from collections import Counter
from sqlalchemy import text

from app.core.database import get_engine


CATEGORIES = (
    "hospital",
    "police",
    "pharmacy",
    "shop",
    "food_establishment"
)


COVERAGE_QUERY = text("""
WITH target AS (
    SELECT ST_SetSRID(
        ST_GeomFromGeoJSON(:geometry), 4326
    ) AS geom
),
regions AS (
    SELECT
        region,
        imported_at,
        ST_MakeEnvelope(
            CAST(bounds->>1 AS double precision),
            CAST(bounds->>0 AS double precision),
            CAST(bounds->>3 AS double precision),
            CAST(bounds->>2 AS double precision),
            4326
        ) AS envelope

    FROM saferoute.activity_datasets
)

SELECT
    region,
    imported_at,

    (
        ST_Covers(envelope, target.geom)

        AND NOT ST_DWithin(
            CAST(ST_Boundary(envelope) AS geography),
            CAST(target.geom AS geography),
            :radius
        )

    ) AS fully_covered

FROM regions
CROSS JOIN target

WHERE ST_DWithin(
    CAST(envelope AS geography),
    CAST(target.geom AS geography),
    :radius
)
""")


FEATURE_QUERY = text("""
WITH target AS (
    SELECT CAST(
        ST_SetSRID(
            ST_GeomFromGeoJSON(:geometry),
            4326
        ) AS geography
    ) AS geog
),
matched AS (

    SELECT DISTINCT ON (f.osm_id)

        f.osm_id,
        f.name,
        f.category,
        f.region,
        f.classification_status,
        f.classification_flags,
        f.tags,

        ST_Y(
            ST_PointOnSurface(CAST(f.geog AS geometry))
        ) AS latitude,

        ST_X(
            ST_PointOnSurface(CAST(f.geog AS geometry))
        ) AS longitude,

        ST_Distance(
            f.geog,
            target.geog
        ) AS proximity_m

    FROM saferoute.activity_features f

    JOIN saferoute.activity_datasets d
        ON d.region = f.region

    CROSS JOIN target

    WHERE ST_DWithin(
        f.geog,
        target.geog,
        :radius
    )

    ORDER BY
        f.osm_id,
        d.imported_at DESC,
        f.region
)

SELECT *
FROM matched

ORDER BY proximity_m, osm_id
""")


def validate_coordinate(coordinate):

    if (
        not isinstance(coordinate, (list, tuple))
        or len(coordinate) != 2
    ):
        raise ValueError("Invalid coordinate")

    lon, lat = coordinate

    for value in (lon, lat):

        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):
            raise ValueError("Invalid coordinate value")

    if not -180 <= lon <= 180:
        raise ValueError("Invalid longitude")

    if not -90 <= lat <= 90:
        raise ValueError("Invalid latitude")


def search_activity(geometry, radius_m):

    if (
        isinstance(radius_m, bool)
        or not isinstance(radius_m, (int, float))
        or not math.isfinite(radius_m)
        or not 1 <= radius_m <= 10000
    ):
        raise ValueError("Invalid search radius")

    if not isinstance(geometry, dict):
        raise ValueError("Invalid geometry")

    geometry_type = geometry.get("type")
    coordinates = geometry.get("coordinates")

    if geometry_type == "Point":

        validate_coordinate(coordinates)

    elif geometry_type == "LineString":

        if (
            not isinstance(coordinates, list)
            or not 2 <= len(coordinates) <= 10000
        ):
            raise ValueError("Invalid route geometry")

        for coordinate in coordinates:
            validate_coordinate(coordinate)

        if len({tuple(c) for c in coordinates}) < 2:
            raise ValueError("Route must have distinct points")

    else:

        raise ValueError("Unsupported geometry type")

    params = {
        "geometry": json.dumps({
            "type": geometry_type,
            "coordinates": coordinates
        }),
        "radius": radius_m
    }

    with get_engine().connect() as connection:

        regions = connection.execute(
            COVERAGE_QUERY, params
        ).mappings().all()

        rows = connection.execute(
            FEATURE_QUERY, params
        ).mappings().all()

    features = []

    for row in rows:

        feature = dict(row)

        feature["proximity_m"] = round(
            feature["proximity_m"], 2
        )

        feature["opening_hours"] = (
            feature["tags"].get("opening_hours")
        )

        feature["availability_verified"] = False

        features.append(feature)

    counts = Counter(
        feature["category"]
        for feature in features
    )

    mapped_counts = Counter(
        feature["category"]
        for feature in features

        if feature["classification_status"] == "mapped"
    )

    if any(region["fully_covered"] for region in regions):

        coverage = "within_imported_region"

    elif regions:

        coverage = "partial_or_unconfirmed"

    else:

        coverage = "outside_imported_regions"

    return {
        "search_type": geometry_type,
        "radius_m": radius_m,
        "count": len(features),
        "counts": {
            category: counts[category]
            for category in CATEGORIES
        },
        "mapped_counts": {
            category: mapped_counts[category]
            for category in CATEGORIES
        },
        "needs_review": sum(
            feature["classification_status"] == "needs_review"
            for feature in features
        ),
        "coverage_status": coverage,
        "regions": [
            region["region"] for region in regions
        ],
        "features": features,
        "source": "Local OpenStreetMap dataset",
        "live_activity_verified": False,
        "attribution": "OpenStreetMap contributors"
    }


def search_nearby_activity(lat, lon, radius_m=2000):

    geometry = {
        "type": "Point",
        "coordinates": [lon, lat]
    }

    return search_activity(geometry, radius_m)


def search_route_activity(geometry, corridor_m=500):

    if (
        not isinstance(geometry, dict)
        or geometry.get("type") != "LineString"
    ):
        raise ValueError("Expected route LineString")

    return search_activity(geometry, corridor_m)
