import json
import math

from collections import defaultdict

from sqlalchemy import text
from app.core.database import get_engine


SAMPLE_INTERVAL_M = 10
SEGMENT_LENGTH_M = 100

LAMP_RADIUS_M = 25
CROSSING_RADIUS_M = 15

MAX_ROUTE_LENGTH_M = 20000


PILOT_BOUNDS = {

    "chennai": (79.9, 12.7, 80.35, 13.25),

    "cuttack": (85.7, 20.35, 86.1, 20.6)

}


ROUTE_QUERY = text("""
    WITH route AS (

        SELECT ST_SetSRID(
            ST_GeomFromGeoJSON(:geometry),
            4326
        ) AS geom

    ),

    bounds AS (

        SELECT ST_MakeEnvelope(
            :west, :south,
            :east, :north, 4326
        ) AS geom

    )

    SELECT

        ST_Length(
            CAST(route.geom AS geography)
        ) AS length_m,

        ST_Covers(
            bounds.geom, route.geom
        )

        AND NOT ST_DWithin(
            CAST(ST_Boundary(bounds.geom) AS geography),
            CAST(route.geom AS geography),
            :radius
        )

        AND EXISTS (
            SELECT 1
            FROM saferoute.road_datasets
            WHERE region = :region
        )

        AS covered

    FROM route, bounds
""")


SAMPLE_QUERY = text("""
    WITH route AS (

        SELECT CAST(
            ST_SetSRID(
                ST_GeomFromGeoJSON(:geometry),
                4326
            ) AS geography
        ) AS geog

    ),

    intervals AS (

        SELECT
            i AS interval_id,

            i * :interval_m AS start_m,

            LEAST(
                (i + 1) * :interval_m,
                :length_m
            ) AS end_m

        FROM generate_series(
            0, :interval_count - 1
        ) AS i

    ),

    samples AS MATERIALIZED (

        SELECT

            interval_id,
            start_m,
            end_m,

            ST_LineInterpolatePoint(

                route.geog,

                ((start_m + end_m) / 2.0)
                / :length_m

            ) AS point

        FROM intervals, route

    )

    SELECT

        s.interval_id,
        s.start_m,
        s.end_m,

        EXISTS (

            SELECT 1

            FROM saferoute.road_features f

            WHERE f.region = :region

            AND f.tags ->> 'highway' = 'street_lamp'

            AND ST_DWithin(
                f.geog,
                s.point,
                :lamp_radius
            )

        ) AS mapped_lamp_nearby,

        EXISTS (

            SELECT 1

            FROM saferoute.road_features f

            WHERE f.region = :region

            AND (
            f.tags ->> 'highway' = 'crossing'
            OR (
                f.tags ->> 'footway' = 'crossing'
                AND ST_GeometryType(
                    f.geog::geometry
                ) = 'ST_LineString'
            )
        )

            AND ST_DWithin(
                f.geog,
                s.point,
                :crossing_radius
            )

        ) AS mapped_crossing_nearby

    FROM samples s

    ORDER BY s.interval_id
""")


COUNT_QUERY = text("""
    WITH route AS (

        SELECT CAST(
            ST_SetSRID(
                ST_GeomFromGeoJSON(:geometry),
                4326
            ) AS geography
        ) AS geog

    )

    SELECT

        COUNT(DISTINCT f.osm_id) FILTER (

            WHERE f.tags ->> 'highway' = 'street_lamp'

            AND ST_DWithin(
                f.geog,
                route.geog,
                :lamp_radius
            )

        ) AS mapped_lamps,

        COUNT(DISTINCT f.osm_id) FILTER (

            WHERE f.tags ->> 'highway' = 'crossing'

            AND ST_DWithin(
                f.geog,
                route.geog,
                :crossing_radius
            )

        ) AS mapped_crossings

    FROM saferoute.road_features f, route

    WHERE f.region = :region

    AND f.tags ->> 'highway' IN (
        'street_lamp', 'crossing'
    )

    AND ST_DWithin(
        f.geog,
        route.geog,
        :lamp_radius
    )
""")


def validate_route(geometry):

    if not isinstance(geometry, dict):
        raise ValueError("Invalid route geometry")

    if geometry.get("type") != "LineString":
        raise ValueError("Expected LineString")

    coordinates = geometry.get("coordinates")

    if not isinstance(coordinates, list):
        raise ValueError("Invalid coordinates")

    if not 2 <= len(coordinates) <= 10000:
        raise ValueError("Invalid route point count")

    cleaned = []

    for point in coordinates:

        if not isinstance(point, (list, tuple)):
            raise ValueError("Invalid coordinate")

        if len(point) < 2:
            raise ValueError("Missing coordinate")

        lon, lat = map(float, point[:2])

        if not all(map(math.isfinite, [lon, lat])):
            raise ValueError("Non-finite coordinates")

        if not -180 <= lon <= 180:
            raise ValueError("Invalid longitude")

        if not -90 <= lat <= 90:
            raise ValueError("Invalid latitude")

        if not cleaned or cleaned[-1] != [lon, lat]:
            cleaned.append([lon, lat])

    if len(cleaned) < 2:
        raise ValueError("Zero-length route")

    return {
        "type": "LineString",
        "coordinates": cleaned
    }


def summarize_samples(samples):

    total = 0.0
    lamp_length = 0.0
    crossing_length = 0.0

    for sample in samples:

        length = float(
            sample["end_m"] - sample["start_m"]
        )

        total += length

        if sample["mapped_lamp_nearby"]:
            lamp_length += length

        if sample["mapped_crossing_nearby"]:
            crossing_length += length

    def percentage(length):

        return round(
            100 * length / total, 2
        ) if total else 0.0

    return {

        "length_m": round(total, 2),

        "mapped_lamp_proximity_pct":
            percentage(lamp_length),

        "mapped_crossing_proximity_pct":
            percentage(crossing_length),

        "unconfirmed_lighting_pct":
            percentage(total - lamp_length),

        "lighting_operation_verified": False,

        "crossing_accessibility_verified": False

    }


def assess_route_support(geometry):

    geometry = validate_route(geometry)

    encoded = json.dumps(geometry)

    with get_engine().connect() as conn:

        selected_region = None
        length_m = None

        for region, bounds in PILOT_BOUNDS.items():

            west, south, east, north = bounds

            info = conn.execute(

                ROUTE_QUERY,

                {
                    "geometry": encoded,
                    "west": west,
                    "south": south,
                    "east": east,
                    "north": north,
                    "region": region,
                    "radius": LAMP_RADIUS_M
                }

            ).mappings().one()

            length_m = float(info["length_m"])

            if info["covered"]:
                selected_region = region
                break

        if not selected_region:

            return {
                "status": "insufficient_dataset_coverage",
                "metrics": None,
                "segments": []
            }

        if not 0 < length_m <= MAX_ROUTE_LENGTH_M:

            return {
                "status": "unsupported_route_length",
                "metrics": None,
                "segments": []
            }

        params = {

            "geometry": encoded,

            "region": selected_region,

            "interval_m": SAMPLE_INTERVAL_M,

            "interval_count": math.ceil(
                length_m / SAMPLE_INTERVAL_M
            ),

            "length_m": length_m,

            "lamp_radius": LAMP_RADIUS_M,

            "crossing_radius": CROSSING_RADIUS_M

        }

        samples = conn.execute(
            SAMPLE_QUERY, params
        ).mappings().all()

        counts = conn.execute(
            COUNT_QUERY, params
        ).mappings().one()

        crossing_inventory = conn.execute(
            text("""
                WITH route AS (
                    SELECT ST_SetSRID(
                        ST_GeomFromGeoJSON(:geometry),
                        4326
                    )::geography AS geog
                )
                SELECT

                    COUNT(*) FILTER (
                        WHERE f.tags ->> 'highway'
                            = 'crossing'
                        AND ST_GeometryType(
                            f.geog::geometry
                        ) = 'ST_Point'
                    ) AS crossing_nodes,

                    COUNT(*) FILTER (
                        WHERE f.tags ->> 'footway'
                            = 'crossing'
                        AND ST_GeometryType(
                            f.geog::geometry
                        ) = 'ST_LineString'
                    ) AS crossing_ways

                FROM saferoute.road_features f, route

                WHERE f.region = :region

                AND (
                    f.tags ->> 'highway' = 'crossing'
                    OR f.tags ->> 'footway' = 'crossing'
                )

                AND ST_DWithin(
                    f.geog,
                    route.geog,
                    :crossing_radius
                )
            """),
            params
        ).mappings().one()


    groups = defaultdict(list)

    for sample in samples:

        segment_id = (
            int(sample["start_m"])
            // SEGMENT_LENGTH_M
        )

        groups[segment_id].append(sample)

    segments = []

    for segment_id, rows in sorted(groups.items()):

        segments.append({

            "segment_id": segment_id,

            "start_m": float(rows[0]["start_m"]),

            "end_m": float(rows[-1]["end_m"]),

            **summarize_samples(rows)

        })

    metrics = summarize_samples(samples)

    metrics["mapped_crossing_nodes"] = int(
        crossing_inventory["crossing_nodes"]
    )

    metrics["mapped_crossing_ways"] = int(
        crossing_inventory["crossing_ways"]
    )

    metrics["physical_crossing_count_verified"] = False


    metrics.update({

        "mapped_lamps": int(counts["mapped_lamps"]),

        "mapped_crossings": int(
            counts["mapped_crossings"]
        )

    })

    return {

        "status": "evaluated",

        "region": selected_region,

        "source": "OpenStreetMap",

        "metrics": metrics,

        "segments": segments,

        "limitations": [

            "Proximity does not establish illumination",

            "Missing mapped lights do not mean darkness",

            "Crossing proximity does not establish accessibility",

            "Dataset completeness is not verified"

        ]

    }

# CROSSING_WAY_SUPPORT_4434

# CROSSING_COUNTS_44345
