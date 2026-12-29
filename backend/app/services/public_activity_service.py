import json
import math

from collections import defaultdict

from sqlalchemy import text
from app.core.database import get_engine

from app.services.route_support_service import (
    validate_route,
    PILOT_BOUNDS,
    SAMPLE_INTERVAL_M,
    SEGMENT_LENGTH_M,
    MAX_ROUTE_LENGTH_M
)


ACTIVITY_RADIUS_M = 100


ROUTE_QUERY = text("""
    WITH route AS (
        SELECT ST_SetSRID(
            ST_GeomFromGeoJSON(:geometry), 4326
        ) AS geom
    ),
    bounds AS (
        SELECT ST_MakeEnvelope(
            :west, :south, :east, :north, 4326
        ) AS geom
    )
    SELECT
        ST_Length(
            CAST(route.geom AS geography)
        ) AS length_m,

        ST_Covers(bounds.geom, route.geom)

        AND NOT ST_DWithin(
            CAST(ST_Boundary(bounds.geom) AS geography),
            CAST(route.geom AS geography),
            :radius
        )

        AND EXISTS (
            SELECT 1
            FROM saferoute.activity_datasets
            WHERE region = :region
        )

        AS covered

    FROM route, bounds
""")


SAMPLE_QUERY = text("""
    WITH route AS (
        SELECT CAST(
            ST_SetSRID(
                ST_GeomFromGeoJSON(:geometry), 4326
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

        COALESCE(a.shop_nearby, FALSE)
            AS shop_nearby,

        COALESCE(a.food_nearby, FALSE)
            AS food_nearby,

        a.nearest_activity_distance_m

    FROM samples s

    LEFT JOIN LATERAL (

        SELECT

            BOOL_OR(f.category = 'shop')
                AS shop_nearby,

            BOOL_OR(f.category = 'food_establishment')
                AS food_nearby,

            MIN(ST_Distance(f.geog, s.point))
                AS nearest_activity_distance_m

        FROM saferoute.activity_features f

        WHERE f.region = :region

        AND f.classification_status = 'mapped'

        AND f.category IN (
            'shop', 'food_establishment'
        )

        AND ST_DWithin(
            f.geog, s.point, :radius
        )

    ) a ON TRUE

    ORDER BY s.interval_id
""")


COUNT_QUERY = text("""
    WITH route AS (
        SELECT CAST(
            ST_SetSRID(
                ST_GeomFromGeoJSON(:geometry), 4326
            ) AS geography
        ) AS geog
    )

    SELECT
        COUNT(DISTINCT f.osm_id) FILTER (
            WHERE f.category = 'shop'
        ) AS mapped_shops,

        COUNT(DISTINCT f.osm_id) FILTER (
            WHERE f.category = 'food_establishment'
        ) AS mapped_food_establishments

    FROM saferoute.activity_features f, route

    WHERE f.region = :region

    AND f.classification_status = 'mapped'

    AND f.category IN (
        'shop', 'food_establishment'
    )

    AND ST_DWithin(
        f.geog, route.geog, :radius
    )
""")


def summarize_activity(samples):

    total = 0.0

    activity_length = 0.0
    shop_length = 0.0
    food_length = 0.0

    current_gap = 0.0
    longest_gap = 0.0

    graded_length = 0.0
    proximity_sum = 0.0

    for sample in samples:

        length = float(
            sample["end_m"] - sample["start_m"]
        )

        total += length

        shop = sample["shop_nearby"]
        food = sample["food_nearby"]

        if shop:
            shop_length += length

        if food:
            food_length += length

        if shop or food:

            activity_length += length
            current_gap = 0.0

            distance = sample.get(
                "nearest_activity_distance_m"
            )

            if distance is not None:

                distance = float(distance)

                if (
                    math.isfinite(distance)
                    and 0 <= distance <= ACTIVITY_RADIUS_M
                ):

                    quality = (
                        100 - 50 * distance
                        / ACTIVITY_RADIUS_M
                    )

                    graded_length += length

                    proximity_sum += length * quality

        else:

            current_gap += length
            longest_gap = max(
                longest_gap, current_gap
            )

    def percentage(value):

        return round(
            100 * value / total, 2
        ) if total else 0.0

    return {

        "length_m": round(total, 2),

        "mapped_activity_proximity_pct":
            percentage(activity_length),

        "mapped_shop_proximity_pct":
            percentage(shop_length),

        "mapped_food_proximity_pct":
            percentage(food_length),

        "no_mapped_activity_pct":
            percentage(total - activity_length),

        "longest_activity_evidence_gap_m":
            round(longest_gap, 2),

        "graded_activity_coverage_pct":
            percentage(graded_length),

        "activity_proximity_index":

            round(proximity_sum / graded_length, 2)
            if graded_length > 0
            else None,

        "actual_public_presence_verified": False,

        "actual_isolation_verified": False

    }


def assess_public_activity(geometry):

    geometry = validate_route(geometry)

    encoded = json.dumps(geometry)

    with get_engine().connect() as conn:

        selected_region = None
        length_m = None

        for region, bounds in PILOT_BOUNDS.items():

            west, south, east, north = bounds

            result = conn.execute(

                ROUTE_QUERY,

                {
                    "geometry": encoded,
                    "region": region,
                    "west": west,
                    "south": south,
                    "east": east,
                    "north": north,
                    "radius": ACTIVITY_RADIUS_M
                }

            ).mappings().one()

            length_m = float(result["length_m"])

            if result["covered"]:
                selected_region = region
                break

        if selected_region is None:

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

            "radius": ACTIVITY_RADIUS_M

        }

        samples = conn.execute(
            SAMPLE_QUERY, params
        ).mappings().all()

        counts = conn.execute(
            COUNT_QUERY, params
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

            **summarize_activity(rows)

        })

    metrics = summarize_activity(samples)

    shops = int(counts["mapped_shops"])

    food = int(
        counts["mapped_food_establishments"]
    )

    metrics.update({

        "mapped_shops": shops,

        "mapped_food_establishments": food,

        "total_mapped_public_establishments":
            shops + food,

        "mapped_establishments_per_km":
            round((shops + food) / (length_m / 1000), 2)

    })

    return {

        "status": "evaluated",

        "region": selected_region,

        "source": "OpenStreetMap",

        "activity_radius_m": ACTIVITY_RADIUS_M,

        "metrics": metrics,

        "segments": segments,

        "limitations": [

            "Mapped establishments are activity proxies",

            "Opening status and pedestrian presence are unverified",

            "Proximity is not walking-network accessibility",

            "Missing mapped activity does not prove isolation",

            "Essential services are excluded"

        ]

    }
