import json
import math

from collections import defaultdict

from sqlalchemy import text
from app.core.database import get_engine

from app.services.route_support_service import (
    validate_route,
    PILOT_BOUNDS,
    ROUTE_QUERY,
    SAMPLE_INTERVAL_M,
    SEGMENT_LENGTH_M,
    MAX_ROUTE_LENGTH_M
)


SEARCH_RADIUS_M = 15
MAX_MEAN_DISTANCE_M = 8
AMBIGUITY_MARGIN_M = 2


MATCH_QUERY = text("""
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
                (start_m + 0.2 * (end_m - start_m))
                / :length_m
            ) AS p1,

            ST_LineInterpolatePoint(
                route.geog,
                (start_m + 0.5 * (end_m - start_m))
                / :length_m
            ) AS midpoint,

            ST_LineInterpolatePoint(
                route.geog,
                (start_m + 0.8 * (end_m - start_m))
                / :length_m
            ) AS p3

        FROM intervals, route
    )

    SELECT
        s.interval_id,
        s.start_m,
        s.end_m,
        r.osm_id,
        r.tags,
        r.mean_distance_m,

        EXISTS (

            SELECT 1

            FROM saferoute.road_features lamp

            WHERE lamp.region = :region

            AND lamp.tags ->> 'highway' = 'street_lamp'

            AND ST_DWithin(
                lamp.geog,
                s.midpoint,
                25
            )

        ) AS mapped_lamp_nearby

    FROM samples s

    LEFT JOIN LATERAL (
        SELECT
            f.osm_id,
            f.tags,

            (
                ST_Distance(f.geog, s.p1)
                + ST_Distance(f.geog, s.midpoint)
                + ST_Distance(f.geog, s.p3)
            ) / 3.0 AS mean_distance_m

        FROM saferoute.road_features f

        WHERE f.region = :region

        AND ST_GeometryType(
            f.geog::geometry
        ) = 'ST_LineString'

        AND ST_DWithin(
            f.geog,
            s.midpoint,
            :search_radius
        )

        ORDER BY mean_distance_m, f.osm_id

        LIMIT 2

    ) r ON TRUE

    ORDER BY
        s.interval_id,
        r.mean_distance_m NULLS LAST
""")


def tag(tags, key):

    return str(
        tags.get(key) or ""
    ).strip().lower()


def classify_lighting(tags):

    value = tag(tags, "lit")

    return {
        "yes": "lit",
        "no": "unlit",
        "limited": "limited"
    }.get(value, "unknown")



def classify_pedestrian(tags):

    foot = tag(tags, "foot")
    access = tag(tags, "access")
    highway = tag(tags, "highway")
    surface = tag(tags, "surface")
    smoothness = tag(tags, "smoothness")

    restricted = {
        "no", "private", "military", "militry"
    }

    permitted = {
        "yes", "designated", "permissive"
    }

    conditional_access = {
        "customers", "destination", "delivery", "permit"
    }

    poor_surface = {

        "mud", "sand", "ground", "earth"

    }

    poor_smoothness = {

        "very_bad", "horrible",

        "very_horrible", "impassable"

    }

    surface_limitation = (

        surface in poor_surface

        or smoothness in poor_smoothness

    )

    if (
        tag(tags, "foot:conditional")
        or tag(tags, "access:conditional")
    ):
        return "unknown"

    if foot in restricted:
        return "unsupported"

    if access in restricted and foot not in permitted:
        return "unsupported"

    if (
        foot in conditional_access
        or (
            access in conditional_access
            and foot not in permitted
        )
    ):
        return "unknown"

    if highway in {
        "construction", "proposed",
        "motorway", "motorway_link"
    }:
        return "unsupported"

    def supported():

        return (
            "partial"
            if surface_limitation
            else "supported"
        )

    if highway in {"footway", "pedestrian"}:
        return supported()

    if highway == "living_street":
        return "partial"

    general = tag(tags, "sidewalk")
    both = tag(tags, "sidewalk:both")
    left = tag(tags, "sidewalk:left")
    right = tag(tags, "sidewalk:right")

    present = {"yes", "both", "lane"}

    absent = {"no", "none"}

    if general in absent and (
        both in present
        or left in present
        or right in present
    ):
        return "unknown"

    if both in present and (
        left in absent or right in absent
    ):
        return "unknown"

    if both in absent and (
        left in present or right in present
    ):
        return "unknown"

    if general == "both" and (
        left in absent
        or right in absent
        or both in absent
    ):
        return "unknown"

    if general in present and both in absent:
        return "unknown"

    if both in present or (
        left in present and right in present
    ):
        return supported()

    if general == "both":
        return supported()

    if (
        general in {"yes", "left", "right"}
        or left in present
        or right in present
    ):
        return "partial"

    if (
        general in absent
        or both in absent
        or (
            left in absent
            and right in absent
        )
    ):
        return "unsupported"

    if highway in {"path", "steps"}:

        if foot in permitted:
            return "partial"

    # Supplementary evidence for pedestrian-accessible
    # local roads with explicitly mapped low speed limits.

    speed = tag(tags, "maxspeed")

    try:

        if speed.endswith("mph"):

            speed_kmh = float(
                speed[:-3].strip()
            ) * 1.609344

        else:

            speed_kmh = float(speed)

    except ValueError:

        speed_kmh = None

    if (

        highway in {
            "residential", "service", "unclassified"
        }

        and foot in permitted

        and speed_kmh is not None

        and 0 < speed_kmh <= 30

        and not surface_limitation

    ):

        return "partial"

    return "unknown"


def classify_match(candidates):

    candidates = [
        r for r in candidates
        if r["osm_id"] is not None
    ]

    if not candidates:
        return "unmatched", {}

    best = candidates[0]

    distance = float(best["mean_distance_m"])

    if distance > MAX_MEAN_DISTANCE_M:
        return "unmatched", {}

    if len(candidates) > 1:

        second = float(
            candidates[1]["mean_distance_m"]
        )

        if second - distance <= AMBIGUITY_MARGIN_M:
            return "ambiguous", {}

    return "matched", best["tags"] or {}


def summarize_intervals(intervals):

    total = 0.0

    matched = defaultdict(float)
    lighting = defaultdict(float)
    pedestrian = defaultdict(float)

    for interval in intervals:

        length = interval["length_m"]

        total += length

        matched[interval["match_status"]] += length

        lighting[interval["lighting"]] += length

        pedestrian[interval["pedestrian"]] += length

    def pct(length):

        return round(
            100 * length / total, 4
        ) if total else 0.0

    return {

        "length_m": round(total, 2),

        "mapped_lamp_proxy_pct": pct(
            sum(
                interval["length_m"]
                for interval in intervals
                if interval.get("lamp_proxy")
            )
        ),

        "matching": {

            "matched_pct": pct(matched["matched"]),

            "ambiguous_pct": pct(matched["ambiguous"]),

            "unmatched_pct": pct(matched["unmatched"])

        },

        "lighting_evidence": {

            "lit_pct": pct(lighting["lit"]),

            "limited_pct": pct(lighting["limited"]),

            "unlit_pct": pct(lighting["unlit"]),

            "unknown_pct": pct(lighting["unknown"])

        },

        "pedestrian_evidence": {

            "supported_pct": pct(pedestrian["supported"]),

            "partial_pct": pct(pedestrian["partial"]),

            "unsupported_pct": pct(pedestrian["unsupported"]),

            "unknown_pct": pct(pedestrian["unknown"])

        }

    }


def assess_route_infrastructure(geometry):

    geometry = validate_route(geometry)
    encoded = json.dumps(geometry)

    with get_engine().connect() as conn:

        selected_region = None
        length_m = None

        for region, bounds in PILOT_BOUNDS.items():

            west, south, east, north = bounds

            row = conn.execute(
                ROUTE_QUERY,
                {
                    "geometry": encoded,
                    "region": region,
                    "west": west,
                    "south": south,
                    "east": east,
                    "north": north,
                    "radius": SEARCH_RADIUS_M
                }
            ).mappings().one()

            length_m = float(row["length_m"])

            if row["covered"]:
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

        rows = conn.execute(
            MATCH_QUERY,
            {
                "geometry": encoded,
                "region": selected_region,
                "length_m": length_m,
                "interval_m": SAMPLE_INTERVAL_M,
                "interval_count": math.ceil(
                    length_m / SAMPLE_INTERVAL_M
                ),
                "search_radius": SEARCH_RADIUS_M
            }
        ).mappings().all()

    groups = defaultdict(list)

    for row in rows:
        groups[row["interval_id"]].append(row)

    intervals = []

    for interval_id, candidates in sorted(groups.items()):

        first = candidates[0]

        start = float(first["start_m"])
        end = float(first["end_m"])

        status, tags = classify_match(candidates)

        lighting = classify_lighting(tags)

        lamp_proxy = (

            status == "matched"

            and lighting == "unknown"

            and bool(first["mapped_lamp_nearby"])

        )

        if lamp_proxy:
            lighting = "limited"

        intervals.append({

            "interval_id": interval_id,

            "start_m": start,

            "end_m": end,

            "length_m": end - start,

            "match_status": status,

            "lighting": lighting,

            "lamp_proxy": lamp_proxy,

            "pedestrian": classify_pedestrian(tags)

        })

    segment_groups = defaultdict(list)

    for interval in intervals:

        segment_id = (
            interval["interval_id"]
            // (SEGMENT_LENGTH_M // SAMPLE_INTERVAL_M)
        )

        segment_groups[segment_id].append(interval)

    segments = [

        {
            "segment_id": segment_id,
            "start_m": round(group[0]["start_m"], 2),
            "end_m": round(group[-1]["end_m"], 2),
            **summarize_intervals(group)
        }

        for segment_id, group
        in sorted(segment_groups.items())

    ]

    return {

        "status": "evaluated",

        "region": selected_region,

        "metrics": summarize_intervals(intervals),

        "segments": segments,

        "limitations": [

            "Road matching is proximity-based, not topology-aware",

            "Ambiguous and unmatched intervals remain unknown",

            "Mapped lighting does not verify lamp operation",

            "Pedestrian infrastructure is not independently audited"

        ]

    }
