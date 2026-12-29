import json
import math

from sqlalchemy import text

from app.core.database import get_engine


SAMPLE_INTERVAL_M = 10

MAX_ROUTE_LENGTH_M = 20000

CRIME_WEIGHT = 21.4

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

)

SELECT ST_Length(geom::geography)

FROM route

""")


ASSESSMENT_QUERY = text("""

WITH route AS (

    SELECT ST_SetSRID(

        ST_GeomFromGeoJSON(:geometry),

        4326

    ) AS geom

),

samples AS MATERIALIZED (

    SELECT

        s AS sample_number,

        ST_LineSubstring(

            r.geom,

            s::double precision / :sample_count,

            (s + 1)::double precision
                / :sample_count

        ) AS segment

    FROM route r

    CROSS JOIN generate_series(

        0, :sample_count - 1

    ) AS s

),

points AS (

    SELECT

        sample_number,

        ST_Length(segment::geography)
            AS length_m,

        ST_LineInterpolatePoint(segment, 0.5)
            AS point

    FROM samples

),

matches AS (

    SELECT

        p.sample_number,

        p.length_m,

        COUNT(j.record_number)
            AS jurisdiction_count,

        MAX(i.experimental_score)
            AS experimental_score,

        MAX(i.component_coverage_pct)
            AS component_coverage_pct,

        MAX(i.reporting_area)
            AS reporting_area,

        MAX(i.reporting_resolution)
            AS reporting_resolution

    FROM points p

    LEFT JOIN saferoute.police_jurisdictions j

        ON j.region = :region

        AND j.geometry_valid

        AND ST_Covers(j.geom, p.point)

    LEFT JOIN
        saferoute.crime_jurisdiction_indicators i

        ON i.dataset_id = j.dataset_id

        AND i.record_number = j.record_number

    GROUP BY p.sample_number, p.length_m

)

SELECT *

FROM matches

ORDER BY sample_number

""")


def unavailable(reason):

    return {

        "status": reason,

        "experimental_crime_score": None,

        "experimental_coverage_pct": 0.0,

        "verified_crime_score": None,

        "verified_coverage_pct": 0.0,

        "scoring_eligible": False,

        "production_scoring_enabled": False

    }


def validate_geometry(geometry):

    if not isinstance(geometry, dict):
        raise ValueError("Invalid geometry")

    if geometry.get("type") != "LineString":
        raise ValueError("LineString required")

    coordinates = geometry.get("coordinates")

    if not isinstance(coordinates, list):
        raise ValueError("Coordinates required")

    if not 2 <= len(coordinates) <= 10000:
        raise ValueError("Invalid coordinate count")

    cleaned = []

    for point in coordinates:

        if len(point) < 2:
            raise ValueError("Invalid point")

        lon, lat = map(float, point[:2])

        if not (

            math.isfinite(lon)

            and math.isfinite(lat)

            and -180 <= lon <= 180

            and -90 <= lat <= 90

        ):

            raise ValueError("Invalid coordinates")

        if not cleaned or cleaned[-1] != [lon, lat]:

            cleaned.append([lon, lat])

    if len(cleaned) < 2:
        raise ValueError("Route has no length")

    return {

        "type": "LineString",

        "coordinates": cleaned

    }


def identify_region(geometry):

    for region, bounds in PILOT_BOUNDS.items():

        west, south, east, north = bounds

        if all(

            west <= lon <= east

            and south <= lat <= north

            for lon, lat in geometry["coordinates"]

        ):

            return region

    return None


def assess_route_crime_indicators(geometry):

    geometry = validate_geometry(geometry)

    region = identify_region(geometry)

    if region is None:

        return unavailable(
            "outside_pilot_region"
        )

    encoded = json.dumps(
        geometry, allow_nan=False
    )

    with get_engine().connect() as conn:

        length = float(

            conn.execute(

                ROUTE_QUERY,

                {"geometry": encoded}

            ).scalar_one()

        )

        if length <= 0:

            return unavailable(
                "zero_length_route"
            )

        if length > MAX_ROUTE_LENGTH_M:

            return unavailable(
                "route_length_limit"
            )

        count = max(

            1,

            math.ceil(
                length / SAMPLE_INTERVAL_M
            )

        )

        rows = conn.execute(

            ASSESSMENT_QUERY,

            {

                "geometry": encoded,

                "sample_count": count,

                "region": region

            }

        ).mappings().all()


    total_length = 0.0

    assessed_length = 0.0

    ambiguous_length = 0.0

    unmapped_length = 0.0

    missing_indicator_length = 0.0

    evidence_length = 0.0

    weighted_score = 0.0

    reporting_areas = {}


    for row in rows:

        distance = float(row["length_m"])

        total_length += distance

        matches = row["jurisdiction_count"]

        if matches == 0:

            unmapped_length += distance

            continue

        if matches != 1:

            ambiguous_length += distance

            continue

        score = row["experimental_score"]

        coverage = row[
            "component_coverage_pct"
        ]

        if (

            score is None

            or coverage is None

            or coverage <= 0

        ):

            missing_indicator_length += distance

            continue

        score = float(score)

        coverage = float(coverage) / 100

        assessed_length += distance

        evidence_length += distance * coverage

        weighted_score += (

            distance * coverage * score

        )

        area_key = (

            row["reporting_area"],

            row["reporting_resolution"]

        )

        reporting_areas[area_key] = (

            reporting_areas.get(area_key, 0)

            + distance

        )


    if total_length <= 0:

        return unavailable(
            "zero_sampled_length"
        )


    coverage_pct = (

        100 * evidence_length / total_length

    )

    score = (

        weighted_score / evidence_length

        if evidence_length > 0

        else None

    )


    return {

        "status": (

            "experimental_evaluated"

            if score is not None

            else "insufficient_crime_evidence"

        ),

        "region": region,

        "reference_year": 2023,

        "route_length_m": round(total_length, 2),

        "sample_count": count,

        "experimental_crime_score": (

            round(score, 4)

            if score is not None

            else None

        ),

        "experimental_coverage_pct":
            round(coverage_pct, 4),

        "mapped_indicator_route_pct":
            round(
                100 * assessed_length / total_length,
                4
            ),

        "ambiguous_route_pct":
            round(
                100 * ambiguous_length / total_length,
                4
            ),

        "unmapped_route_pct":
            round(
                100 * unmapped_length / total_length,
                4
            ),

        "missing_indicator_route_pct":
            round(
                100 * missing_indicator_length
                / total_length,
                4
            ),

        "potential_overall_coverage_pct_points":

            round(

                CRIME_WEIGHT * coverage_pct / 100,

                4

            ),

        "reporting_areas": [

            {

                "area_name": area,

                "spatial_resolution": resolution,

                "route_coverage_pct": round(

                    100 * distance / total_length,

                    4

                )

            }

            for (area, resolution), distance

            in sorted(reporting_areas.items())

        ],

        "verified_crime_score": None,

        "verified_coverage_pct": 0.0,

        "scoring_eligible": False,

        "production_scoring_enabled": False,

        "limitations": [

            "Experimental historical crime indicator",

            "Historical boundary compatibility "
            "not verified",

            "Not a street-level crime probability",

            "Broader reporting areas cannot "
            "distinguish roads within the same area"

        ]

    }
