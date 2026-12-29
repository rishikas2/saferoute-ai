import json
import math

from collections import defaultdict

from sqlalchemy import text
from app.core.database import get_engine

from app.services.route_support_service import (
    validate_route,
    PILOT_BOUNDS,
    SAMPLE_INTERVAL_M,
    MAX_ROUTE_LENGTH_M
)


REFERENCE_YEAR = 2023


ROUTE_QUERY = text("""
    WITH route AS (
        SELECT ST_SetSRID(
            ST_GeomFromGeoJSON(:geometry), 4326
        ) AS geom
    )

    SELECT

        ST_Length(geom::geography) AS length_m,

        ST_Covers(
            ST_MakeEnvelope(
                :west, :south,
                :east, :north, 4326
            ),
            geom
        ) AS covered

    FROM route
""")


BOUNDARY_QUERY = text("""
    WITH route AS (

        SELECT ST_SetSRID(
            ST_GeomFromGeoJSON(:geometry), 4326
        )::geography AS geog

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
        ) AS g(i)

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
            )::geometry AS point

        FROM intervals, route

    )

    SELECT

        s.interval_id,
        s.start_m,
        s.end_m,

        j.dataset_id,
        j.record_number,
        j.area_name,

        j.historical_boundary_verified,

        j.raw_feature -> 'properties'
            ->> 'district_name' AS district

    FROM samples s

    LEFT JOIN saferoute.police_jurisdictions j

        ON j.region = :region

        AND j.geometry_valid

        AND j.geom IS NOT NULL

        AND ST_Covers(j.geom, s.point)

    ORDER BY s.interval_id, j.record_number
""")


CUTTACK_STATISTICS = text("""
    SELECT

        LOWER(TRIM(area_name)) AS station_key,

        MIN(registered_cases) AS registered_cases,

        MIN(source_reference) AS source_reference

    FROM saferoute.crime_statistics

    WHERE region = 'cuttack'

    AND spatial_resolution = 'police_station'

    AND reporting_year = :year

    AND crime_category = 'all_registered_cases'

    GROUP BY LOWER(TRIM(area_name))

    HAVING COUNT(DISTINCT registered_cases) = 1
""")


CHENNAI_STATISTICS = text("""
    SELECT

        area_name,

        MIN(registered_cases) AS registered_cases,

        MIN(reported_population) AS population,

        MIN(reported_crime_rate) AS reported_crime_rate

    FROM saferoute.crime_statistics

    WHERE region = 'chennai'

    AND spatial_resolution = 'district_or_city'

    AND reporting_year = :year

    AND crime_category = 'total_ipc_sll'

    GROUP BY area_name

    HAVING COUNT(DISTINCT registered_cases) = 1

    ORDER BY area_name
""")


def assess_crime_context(geometry):

    geometry = validate_route(geometry)

    encoded = json.dumps(geometry)

    with get_engine().connect() as conn:

        region = None
        length_m = None

        for candidate, bounds in PILOT_BOUNDS.items():

            west, south, east, north = bounds

            row = conn.execute(

                ROUTE_QUERY,

                {
                    "geometry": encoded,
                    "west": west,
                    "south": south,
                    "east": east,
                    "north": north
                }

            ).mappings().one()

            length_m = float(row["length_m"])

            if row["covered"]:
                region = candidate
                break

        if region is None:

            return {
                "status": "insufficient_dataset_coverage",
                "scoring_eligible": False
            }

        if not 0 < length_m <= MAX_ROUTE_LENGTH_M:

            return {
                "status": "unsupported_route_length",
                "scoring_eligible": False
            }

        rows = conn.execute(

            BOUNDARY_QUERY,

            {
                "geometry": encoded,
                "region": region,
                "length_m": length_m,
                "interval_m": SAMPLE_INTERVAL_M,
                "interval_count": math.ceil(
                    length_m / SAMPLE_INTERVAL_M
                )
            }

        ).mappings().all()

        station_statistics = {}

        regional_reference = []

        if region == "cuttack":

            station_statistics = {

                row["station_key"]: dict(row)

                for row in conn.execute(

                    CUTTACK_STATISTICS,

                    {"year": REFERENCE_YEAR}

                ).mappings()

            }

        else:

            for row in conn.execute(

                CHENNAI_STATISTICS,

                {"year": REFERENCE_YEAR}

            ).mappings():

                regional_reference.append({

                    "area_name": row["area_name"],

                    "registered_cases":
                        row["registered_cases"],

                    "reported_population":
                        float(row["population"])
                        if row["population"] is not None
                        else None,

                    "reported_crime_rate_per_lakh":
                        float(row["reported_crime_rate"])
                        if row["reported_crime_rate"] is not None
                        else None,

                    "matched_to_route": False

                })


    groups = defaultdict(list)

    for row in rows:
        groups[row["interval_id"]].append(row)

    jurisdictions = {}

    unique_length = 0.0
    ambiguous_length = 0.0
    unmapped_length = 0.0
    historical_name_match_length = 0.0

    for interval_id, candidates in sorted(groups.items()):

        first = candidates[0]

        length = float(
            first["end_m"] - first["start_m"]
        )

        matches = [

            row for row in candidates

            if row["record_number"] is not None

        ]

        if not matches:

            unmapped_length += length
            continue

        if len(matches) > 1:

            ambiguous_length += length
            continue

        row = matches[0]

        unique_length += length

        key = (
            row["dataset_id"],
            row["record_number"]
        )

        if key not in jurisdictions:

            historical = station_statistics.get(
                row["area_name"].strip().lower()
            )

            jurisdictions[key] = {

                "area_name": row["area_name"],

                "district": row["district"],

                "route_length_m": 0.0,

                "historical_boundary_verified":
                    row["historical_boundary_verified"],

                "historical_cases_2023":

                    historical["registered_cases"]
                    if historical
                    else None,

                "historical_name_match":
                    historical is not None,

                "source_reference":

                    historical["source_reference"]
                    if historical
                    else None

            }

        item = jurisdictions[key]

        item["route_length_m"] += length

        if item["historical_name_match"]:

            historical_name_match_length += length


    def pct(value):

        return round(
            100 * value / length_m, 2
        )


    result_areas = []

    for item in jurisdictions.values():

        item["route_coverage_pct"] = pct(
            item["route_length_m"]
        )

        item["route_length_m"] = round(
            item["route_length_m"], 2
        )

        result_areas.append(item)


    return {

        "status": "evaluated",

        "region": region,

        "reference_year": REFERENCE_YEAR,

        "route_length_m": round(length_m, 2),

        "unique_boundary_coverage_pct":
            pct(unique_length),

        "ambiguous_boundary_coverage_pct":
            pct(ambiguous_length),

        "unmapped_boundary_coverage_pct":
            pct(unmapped_length),

        "historical_name_match_coverage_pct":
            pct(historical_name_match_length),

        "jurisdictions": result_areas,

        "regional_reference": regional_reference,

        "crime_score": None,

        "scoring_eligible": False,

        "limitations": [

            "Historical jurisdiction compatibility is unverified",

            "Name matches are not historical boundary verification",

            "Raw crime counts are not individual crime probabilities",

            "Chennai subdivision statistics require verified station mappings",

            "Historical crime context is not street-level incident evidence"

        ]

    }
