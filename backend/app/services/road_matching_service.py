import json
import math
from collections import Counter

from sqlalchemy import text

from app.core.database import get_engine


SAMPLE_INTERVAL_M = 10
SEARCH_RADIUS_M = 15
MAX_MEAN_DISTANCE_M = 8
AMBIGUITY_MARGIN_M = 2
MAX_ROUTE_LENGTH_M = 20000


ROUTE_INFO_QUERY = text("""
WITH route AS (

    SELECT ST_SetSRID(
        ST_GeomFromGeoJSON(:geometry),
        4326
    ) AS geom

),

regions AS (

    SELECT
        region,

        ST_MakeEnvelope(
            CAST(bounds ->> 1 AS double precision),
            CAST(bounds ->> 0 AS double precision),
            CAST(bounds ->> 3 AS double precision),
            CAST(bounds ->> 2 AS double precision),
            4326
        ) AS geom

    FROM saferoute.road_datasets

)

SELECT

    ST_Length(
        CAST(route.geom AS geography)
    ) AS length_m,

    ARRAY(

        SELECT regions.region

        FROM regions

        WHERE ST_Covers(
            regions.geom,
            route.geom
        )

        AND NOT ST_DWithin(

            CAST(
                ST_Boundary(regions.geom)
                AS geography
            ),

            CAST(route.geom AS geography),

            :radius

        )

    ) AS covered_regions

FROM route
""")


MATCH_QUERY = text("""
WITH route AS (

    SELECT CAST(

        ST_SetSRID(
            ST_GeomFromGeoJSON(:geometry),
            4326
        )

        AS geography

    ) AS geog

),

intervals AS (

    SELECT
        route.geog,
        number AS interval_id,

        number * :interval_m AS start_m,

        LEAST(
            (number + 1) * :interval_m,
            :length_m
        ) AS end_m

    FROM route

    CROSS JOIN generate_series(
        0,
        CAST(:interval_count AS integer) - 1
    ) AS number

),

samples AS MATERIALIZED (

    SELECT
        interval_id,
        start_m,
        end_m,

        ST_LineInterpolatePoint(

            geog,

            (
                start_m +
                0.2 * (end_m - start_m)
            ) / :length_m

        ) AS point_a,

        ST_LineInterpolatePoint(

            geog,

            (
                start_m +
                0.5 * (end_m - start_m)
            ) / :length_m

        ) AS point_b,

        ST_LineInterpolatePoint(

            geog,

            (
                start_m +
                0.8 * (end_m - start_m)
            ) / :length_m

        ) AS point_c

    FROM intervals

)

SELECT
    s.interval_id,
    s.start_m,
    s.end_m,

    ST_Y(
        CAST(s.point_b AS geometry)
    ) AS latitude,

    ST_X(
        CAST(s.point_b AS geometry)
    ) AS longitude,

    COALESCE(
        candidates.matches,
        CAST('[]' AS jsonb)
    ) AS candidates

FROM samples s

LEFT JOIN LATERAL (

    SELECT JSONB_AGG(

        TO_JSONB(ranked)
        ORDER BY ranked.mean_distance_m

    ) AS matches

    FROM (

        SELECT *

        FROM (

            SELECT DISTINCT ON (r.osm_id)

                r.osm_id,
                r.region,
                r.name,
                r.tags,

                (
                    ST_Distance(r.geog, s.point_a) +
                    ST_Distance(r.geog, s.point_b) +
                    ST_Distance(r.geog, s.point_c)
                ) / 3.0 AS mean_distance_m

            FROM saferoute.road_features r

            WHERE r.category = 'road'

            AND r.region IN (

                SELECT JSONB_ARRAY_ELEMENTS_TEXT(
                    CAST(:regions AS jsonb)
                )

            )

            AND ST_DWithin(

                r.geog,
                s.point_b,
                :radius

            )

            ORDER BY
                r.osm_id,
                mean_distance_m,
                r.region

        ) unique_roads

        ORDER BY
            mean_distance_m,
            osm_id

        LIMIT 2

    ) ranked

) candidates ON TRUE

ORDER BY s.interval_id
""")


def validate_geometry(geometry):

    if not isinstance(geometry, dict):
        raise ValueError("Route geometry must be an object")

    if geometry.get("type") != "LineString":
        raise ValueError("Expected a GeoJSON LineString")

    coordinates = geometry.get("coordinates")

    if not isinstance(coordinates, list):
        raise ValueError("Invalid route coordinates")

    if not 2 <= len(coordinates) <= 10000:
        raise ValueError("Invalid route coordinate count")

    normalized = []

    for coordinate in coordinates:

        if (
            not isinstance(coordinate, (list, tuple))
            or len(coordinate) != 2
        ):
            raise ValueError("Expected longitude and latitude")

        lon, lat = map(float, coordinate)

        if not math.isfinite(lon) or not math.isfinite(lat):
            raise ValueError("Non-finite coordinates")

        if not -180 <= lon <= 180:
            raise ValueError("Invalid longitude")

        if not -90 <= lat <= 90:
            raise ValueError("Invalid latitude")

        point = [lon, lat]

        if not normalized or normalized[-1] != point:
            normalized.append(point)

    if len(normalized) < 2:
        raise ValueError("Route has no measurable length")

    return {
        "type": "LineString",
        "coordinates": normalized
    }


def classify_match(candidates):

    if not candidates:

        return "unmatched"

    best = candidates[0]["mean_distance_m"]

    if best > MAX_MEAN_DISTANCE_M:

        return "unmatched"

    if len(candidates) > 1:

        second = candidates[1]["mean_distance_m"]

        if second - best <= AMBIGUITY_MARGIN_M:

            return "ambiguous"

    return "matched"


def match_route_roads(geometry):

    geometry = validate_geometry(geometry)

    encoded = json.dumps(geometry)

    with get_engine().connect() as conn:

        conn.execute(text("SET TRANSACTION READ ONLY"))

        info = conn.execute(

            ROUTE_INFO_QUERY,

            {
                "geometry": encoded,
                "radius": SEARCH_RADIUS_M
            }

        ).mappings().one()

        length = float(info["length_m"])

        regions = list(info["covered_regions"] or [])

        if length <= 0:

            raise ValueError("Route length must be positive")

        if length > MAX_ROUTE_LENGTH_M:

            return {
                "status": "route_too_long",
                "length_m": round(length, 2),
                "matched_coverage_pct": None,
                "intervals": []
            }

        if not regions:

            return {
                "status": "insufficient_regional_coverage",
                "length_m": round(length, 2),
                "matched_coverage_pct": None,
                "intervals": []
            }

        rows = conn.execute(

            MATCH_QUERY,

            {
                "geometry": encoded,
                "interval_m": SAMPLE_INTERVAL_M,
                "length_m": length,
                "interval_count": math.ceil(
                    length / SAMPLE_INTERVAL_M
                ),
                "radius": SEARCH_RADIUS_M,
                "regions": json.dumps(regions)
            }

        ).mappings().all()

    intervals = []

    lengths = Counter()

    road_ids = set()

    for row in rows:

        candidates = row["candidates"]

        status = classify_match(candidates)

        interval_length = row["end_m"] - row["start_m"]

        lengths[status] += interval_length

        matched_road = (

            candidates[0]

            if status == "matched"

            else None

        )

        if matched_road:

            road_ids.add(matched_road["osm_id"])

        intervals.append({

            "interval_id": row["interval_id"],

            "start_m": round(row["start_m"], 3),

            "end_m": round(row["end_m"], 3),

            "length_m": round(interval_length, 3),

            "latitude": row["latitude"],

            "longitude": row["longitude"],

            "status": status,

            "road": matched_road,

            "candidates": candidates

        })

    return {

        "status": "evaluated",

        "regions": regions,

        "length_m": round(length, 2),

        "interval_count": len(intervals),

        "unique_matched_roads": len(road_ids),

        "matched_coverage_pct": round(
            lengths["matched"] / length * 100,
            2
        ),

        "ambiguous_coverage_pct": round(
            lengths["ambiguous"] / length * 100,
            2
        ),

        "unmatched_coverage_pct": round(
            lengths["unmatched"] / length * 100,
            2
        ),

        "intervals": intervals

    }
