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

from app.services.public_activity_service import (
    ROUTE_QUERY
)


SERVICE_RADIUS_M = 500
PREFERRED_SERVICE_DISTANCE_M = 200

CATEGORIES = (
    "hospital",
    "police",
    "pharmacy"
)


# Conservative filtering of questionable facility classifications.
# These checks do not independently verify facility accuracy.

ELIGIBILITY = """
    f.classification_status = 'mapped'

    AND f.category IN (
        'hospital', 'police', 'pharmacy'
    )

    AND LOWER(
        COALESCE(f.tags ->> 'access', '')
    ) NOT IN ('no', 'private', 'military')

    AND (

        (
            f.category = 'hospital'

            AND (
                f.tags ->> 'amenity' = 'hospital'
                OR f.tags ->> 'healthcare' = 'hospital'
            )

            AND COALESCE(f.name, '') !~*
                '(medplus|medical store|medical shop|medicines|pharmacy|diagnostic|dental|beauty|laboratory|bp labs|nursing home)'
        )

        OR

        (
            f.category = 'police'
            AND f.tags ->> 'amenity' = 'police'

            AND COALESCE(f.name, '') !~*
                '(police quarters|police housing|police residential|traffic police)'
        )

        OR

        (
            f.category = 'pharmacy'

            AND (
                f.tags ->> 'amenity' = 'pharmacy'
                OR f.tags ->> 'healthcare' = 'pharmacy'
            )
        )

    )
"""


SAMPLE_QUERY = text(f"""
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

        a.hospital_distance_m,
        a.police_distance_m,
        a.pharmacy_distance_m

    FROM samples s

    LEFT JOIN LATERAL (

        SELECT

            MIN(
                ST_Distance(f.geog, s.point)
            ) FILTER (
                WHERE f.category = 'hospital'
            ) AS hospital_distance_m,

            MIN(
                ST_Distance(f.geog, s.point)
            ) FILTER (
                WHERE f.category = 'police'
            ) AS police_distance_m,

            MIN(
                ST_Distance(f.geog, s.point)
            ) FILTER (
                WHERE f.category = 'pharmacy'
            ) AS pharmacy_distance_m

        FROM saferoute.activity_features f

        WHERE f.region = :region

        AND ({ELIGIBILITY})

        AND ST_DWithin(
            f.geog, s.point, :radius
        )

    ) a ON TRUE

    ORDER BY s.interval_id
""")


COUNT_QUERY = text(f"""
    WITH route AS (

        SELECT CAST(
            ST_SetSRID(
                ST_GeomFromGeoJSON(:geometry),
                4326
            ) AS geography
        ) AS geog

    )

    SELECT

        f.category,

        COUNT(DISTINCT f.osm_id)
            AS mapped_count

    FROM saferoute.activity_features f, route

    WHERE f.region = :region

    AND ({ELIGIBILITY})

    AND ST_DWithin(
        f.geog, route.geog, :radius
    )

    GROUP BY f.category
""")


def summarize_services(samples):

    total = 0.0

    covered = {
        category: 0.0
        for category in CATEGORIES
    }

    proximity_weighted = covered.copy()
    graded_length = covered.copy()

    current_gap = covered.copy()
    longest_gap = covered.copy()

    nearest = {
        category: None
        for category in CATEGORIES
    }

    any_service_length = 0.0
    all_services_length = 0.0

    for sample in samples:

        length = float(
            sample["end_m"] - sample["start_m"]
        )

        total += length

        available = []

        for category in CATEGORIES:

            distance = sample[
                f"{category}_distance_m"
            ]

            found = distance is not None

            available.append(found)

            if found:

                distance = float(distance)

                covered[category] += length

                if (
                    math.isfinite(distance)
                    and 0 <= distance <= SERVICE_RADIUS_M
                ):

                    if distance <= PREFERRED_SERVICE_DISTANCE_M:

                        quality = 100.0

                    else:

                        quality = 100 - 50 * (
                            distance - PREFERRED_SERVICE_DISTANCE_M
                        ) / (
                            SERVICE_RADIUS_M
                            - PREFERRED_SERVICE_DISTANCE_M
                        )

                    graded_length[category] += length

                    proximity_weighted[category] += (
                        length * quality
                    )

                current_gap[category] = 0.0

                if nearest[category] is None:

                    nearest[category] = distance

                else:

                    nearest[category] = min(
                        nearest[category],
                        distance
                    )

            else:

                current_gap[category] += length

                longest_gap[category] = max(
                    longest_gap[category],
                    current_gap[category]
                )

        if any(available):
            any_service_length += length

        if all(available):
            all_services_length += length

    def percentage(length):

        return round(
            100 * length / total, 2
        ) if total else 0.0

    categories = {}

    for category in CATEGORIES:

        categories[category] = {

            "graded_service_coverage_pct":

                percentage(graded_length[category]),

            "service_proximity_index":

                round(
                    proximity_weighted[category]
                    / graded_length[category],
                    4
                )

                if graded_length[category] > 0
                else None,

            "mapped_distribution_index":

                round(
                    proximity_weighted[category]
                    / total,
                    4
                )

                if total > 0
                else None,

            "mapped_proximity_pct":
                percentage(covered[category]),

            "no_mapped_service_pct":
                percentage(
                    total - covered[category]
                ),

            "longest_evidence_gap_m":
                round(longest_gap[category], 2),

            "minimum_sample_distance_m":

                round(nearest[category], 2)

                if nearest[category] is not None
                else None

        }

    return {

        "length_m": round(total, 2),

        "any_service_proximity_pct":
            percentage(any_service_length),

        "all_service_types_proximity_pct":
            percentage(all_services_length),

        "categories": categories,

        "operational_availability_verified": False,

        "emergency_accessibility_verified": False

    }


def assess_essential_services(geometry):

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
                    "radius": SERVICE_RADIUS_M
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

            "radius": SERVICE_RADIUS_M

        }

        samples = conn.execute(
            SAMPLE_QUERY, params
        ).mappings().all()

        counts = conn.execute(
            COUNT_QUERY, params
        ).mappings().all()

    mapped_counts = {

        category: 0

        for category in CATEGORIES

    }

    for row in counts:

        mapped_counts[row["category"]] = int(
            row["mapped_count"]
        )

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

            **summarize_services(rows)

        })

    metrics = summarize_services(samples)

    metrics["mapped_counts"] = mapped_counts

    metrics["total_mapped_service_features"] = sum(
        mapped_counts.values()
    )

    return {

        "status": "evaluated",

        "region": selected_region,

        "source": "OpenStreetMap",

        "service_radius_m": SERVICE_RADIUS_M,

        "metrics": metrics,

        "segments": segments,

        "limitations": [

            "Mapped facilities are not independently verified",

            "Proximity is not walking-network accessibility",

            "Opening hours and emergency capacity are unverified",

            "Multiple OSM features may represent one facility",

            "Missing mapped facilities do not prove absence",

            "Essential-service presence is not a crime probability"

        ]

    }
