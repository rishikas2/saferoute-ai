import json

from sqlalchemy import text

from app.core.database import get_engine
from app.services.activity_service import (
    search_route_activity
)


SEGMENT_LENGTH_M = 100
CORRIDOR_M = 500


SEGMENT_QUERY = text("""
WITH target AS (

    SELECT CAST(
        ST_SetSRID(
            ST_GeomFromGeoJSON(:geometry),
            4326
        ) AS geography
    ) AS geog

),

measured AS (

    SELECT
        geog,
        ST_Length(geog) AS total_m

    FROM target

),

segments AS (

    SELECT

        i + 1 AS segment_id,

        i * :segment_length AS start_m,

        LEAST(
            (i + 1) * :segment_length,
            total_m
        ) AS end_m,

        ST_LineSubstring(
            geog,

            CAST(
                i * :segment_length
                AS double precision
            ) / total_m,

            LEAST(
                (i + 1) * :segment_length / total_m,
                1.0
            )

        ) AS geog

    FROM measured

    CROSS JOIN LATERAL generate_series(
        0,
        CAST(
            CEIL(total_m / :segment_length)
            AS integer
        ) - 1
    ) AS i

    WHERE total_m > 0
    AND total_m <= 100000

)

SELECT

    s.segment_id,
    s.start_m,
    s.end_m,

    COUNT(DISTINCT f.osm_id) AS activity_count,

    COUNT(DISTINCT f.osm_id)
        FILTER (
            WHERE f.category = 'hospital'
        ) AS hospital_count,

    COUNT(DISTINCT f.osm_id)
        FILTER (
            WHERE f.category = 'police'
        ) AS police_count,

    COUNT(DISTINCT f.osm_id)
        FILTER (
            WHERE f.category = 'pharmacy'
        ) AS pharmacy_count,

    COUNT(DISTINCT f.osm_id)
        FILTER (
            WHERE f.category = 'shop'
        ) AS shop_count,

    COUNT(DISTINCT f.osm_id)
        FILTER (
            WHERE f.category = 'food_establishment'
        ) AS food_count

FROM segments s

LEFT JOIN saferoute.activity_features f

    ON f.classification_status = 'mapped'

    AND ST_DWithin(
        f.geog,
        s.geog,
        :corridor
    )

GROUP BY
    s.segment_id,
    s.start_m,
    s.end_m

ORDER BY s.segment_id
""")


def summarize_segments(segments):

    total_length = 0
    covered_length = 0

    current_gap = 0
    longest_gap = 0

    for segment in segments:

        length = (
            segment["end_m"]
            - segment["start_m"]
        )

        total_length += length

        if segment["activity_count"] > 0:

            covered_length += length

            current_gap = 0

            segment["activity_status"] = (
                "mapped_activity_nearby"
            )

        else:

            current_gap += length

            longest_gap = max(
                longest_gap,
                current_gap
            )

            segment["activity_status"] = (
                "no_mapped_activity_found"
            )

    if total_length <= 0:
        raise ValueError("Invalid route length")

    return {

        "route_length_m": round(total_length, 2),

        "mapped_activity_coverage_percent": round(
            covered_length / total_length * 100,
            2
        ),

        "longest_mapped_activity_gap_m": round(
            longest_gap, 2
        ),

        "segment_count": len(segments)
    }


def assess_route_activity(geometry):

    discovery = search_route_activity(
        geometry,
        corridor_m=CORRIDOR_M
    )

    if discovery["coverage_status"] != (
        "within_imported_region"
    ):

        return {
            **discovery,
            "assessment_status": "insufficient_coverage",
            "activity_metrics": None,
            "segments": []
        }

    with get_engine().connect() as connection:

        rows = connection.execute(
            SEGMENT_QUERY,
            {
                "geometry": json.dumps(geometry),
                "segment_length": SEGMENT_LENGTH_M,
                "corridor": CORRIDOR_M
            }
        ).mappings().all()

    segments = [
        dict(row) for row in rows
    ]

    if not segments:

        raise ValueError(
            "Route must have a positive length "
            "and be no longer than 100 km"
        )

    metrics = summarize_segments(segments)

    return {

        **discovery,

        "assessment_status": "complete",

        "activity_metrics": metrics,

        "segments": segments,

        "segment_length_m": SEGMENT_LENGTH_M,

        "live_activity_verified": False
    }
