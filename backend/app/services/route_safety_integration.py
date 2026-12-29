import asyncio
import logging
import math

from datetime import datetime, timezone

from app.core.safety_config import SAFETY_WEIGHTS

from app.services.crime_context_service import assess_crime_context

from app.services.safety_feature_service import (
    assess_route_infrastructure
)

from app.services.route_support_service import (
    assess_route_support
)

from app.services.public_activity_service import (
    assess_public_activity
)

from app.services.essential_service_assessment import (
    assess_essential_services
)

from app.services.time_assessment_service import (
    assess_route_daylight
)

from app.services.safety_score_service import (
    build_safety_score
)

from app.services.route_comparison_service import (
    compare_route_assessments
)


logger = logging.getLogger(__name__)


def get_duration_seconds(route):

    fields = (
        ("duration_seconds", 1),
        ("duration_s", 1),
        ("duration_minutes", 60)
    )

    for field, multiplier in fields:

        value = route.get(field)

        if value is None:
            continue

        try:
            seconds = float(value) * multiplier
        except (TypeError, ValueError):
            continue

        if math.isfinite(seconds) and 0 < seconds <= 86400:
            return seconds

    return None


def build_route_assessment(route, departure_time):

    geometry = route["geometry"]

    errors = []

    def evaluate(name, function, *args, **kwargs):

        try:
            return function(*args, **kwargs)

        except Exception as exc:

            errors.append(name)

            logger.warning(
                "Safety assessment failed: %s (%s)",
                name,
                type(exc).__name__
            )

            return None

    infrastructure = evaluate(
        "infrastructure",
        assess_route_infrastructure,
        geometry
    )

    support = evaluate(
        "streetlight_and_crossing_support",
        assess_route_support,
        geometry
    )

    activity = evaluate(
        "public_activity",
        assess_public_activity,
        geometry
    )

    services = evaluate(
        "essential_services",
        assess_essential_services,
        geometry
    )

    time_context = evaluate(
        "daylight",
        assess_route_daylight,
        geometry,
        duration_s=get_duration_seconds(route),
        departure_time=departure_time
    )

    metrics = (
        (infrastructure or {}).get("metrics")
        or {}
    )

    score = build_safety_score(

        weights=SAFETY_WEIGHTS,

        lighting_evidence=metrics.get(
            "lighting_evidence"
        ),

        pedestrian_evidence=metrics.get(
            "pedestrian_evidence"
        ),

        public_activity=activity,

        essential_services=services,

        time_context=time_context,

        lighting_segments=(
            (infrastructure or {}).get("segments")
        )

    )

    try:

        score["crime_context"] = assess_crime_context(
            geometry
        )

    except Exception as exc:

        logger.warning(
            "Crime context assessment failed: %s",
            type(exc).__name__
        )

        score["crime_context"] = {
            "status": "unavailable",
            "scoring_eligible": False
        }

    score["assessment_errors"] = errors

    score["supporting_evidence"] = {

        "road_matching": metrics.get("matching"),

        "streetlights_and_crossings":
            (support or {}).get("metrics"),

        "public_activity":
            (activity or {}).get("metrics"),

        "essential_services":
            (services or {}).get("metrics")

    }

    if errors:

        score["warnings"].append(
            "Some assessment components could not be evaluated."
        )

    return score


async def attach_route_safety(routes):

    enriched = []
    assessments = []

    departure_time = datetime.now(timezone.utc)

    for route in routes:

        item = dict(route)

        try:

            assessment = await asyncio.to_thread(
                build_route_assessment,
                route,
                departure_time
            )

        except Exception as exc:

            logger.warning(
                "Combined safety assessment failed: %s",
                type(exc).__name__
            )

            assessment = {
                "status": "unavailable",
                "safety_score": None,
                "evidence_coverage_pct": 0,
                "warnings": [
                    "Safety assessment is currently unavailable."
                ]
            }

        item["safety_assessment"] = assessment

        enriched.append(item)

        assessments.append(

            None

            if assessment.get("assessment_errors")

            else assessment

        )

    comparison = compare_route_assessments(
        assessments
    )

    return enriched, comparison


# EXPERIMENTAL_CRIME_INTEGRATION_4426

from app.services.experimental_crime_integration import (
    attach_experimental_crime
)

_build_verified_route_assessment = build_route_assessment


def build_route_assessment(route, *args, **kwargs):

    assessment = _build_verified_route_assessment(
        route, *args, **kwargs
    )

    if not isinstance(assessment, dict):
        return assessment

    return attach_experimental_crime(
        assessment,
        route["geometry"]
    )
