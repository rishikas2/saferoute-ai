import asyncio
import logging

from app.services.route_activity_service import (
    assess_route_activity
)


logger = logging.getLogger(__name__)


def build_activity_result(geometry):

    result = assess_route_activity(geometry)

    metrics = result["activity_metrics"]

    if metrics is not None:

        metrics = dict(metrics)

        length_km = metrics["route_length_m"] / 1000

        mapped_count = sum(
            result["mapped_counts"].values()
        )

        metrics["mapped_establishments_per_km"] = round(
            mapped_count / length_km,
            2
        )

    feature_fields = (
        "osm_id",
        "name",
        "category",
        "latitude",
        "longitude",
        "proximity_m",
        "classification_status",
        "classification_flags",
        "opening_hours",
        "availability_verified"
    )

    features = [
        {
            key: feature.get(key)
            for key in feature_fields
        }
        for feature in result["features"]
    ]

    return {
        "assessment_status": result["assessment_status"],
        "coverage_status": result["coverage_status"],
        "corridor_m": result["radius_m"],
        "regions": result["regions"],
        "count": result["count"],
        "counts": result["counts"],
        "mapped_counts": result["mapped_counts"],
        "needs_review": result["needs_review"],
        "activity_metrics": metrics,
        "features": features,
        "segments": result["segments"],
        "source": result["source"],
        "attribution": result["attribution"],
        "live_activity_verified": False
    }


async def attach_route_activity(routes):

    enriched_routes = []

    for route in routes:

        enriched = dict(route)

        try:

            enriched["activity"] = await asyncio.to_thread(
                build_activity_result,
                route["geometry"]
            )

        except Exception as exc:

            logger.warning(
                "Route activity assessment failed: %s",
                type(exc).__name__
            )

            enriched["activity"] = {
                "assessment_status": "unavailable",
                "coverage_status": "unknown",
                "count": None,
                "counts": None,
                "mapped_counts": None,
                "activity_metrics": None,
                "features": [],
                "segments": [],
                "live_activity_verified": False
            }

        enriched_routes.append(enriched)

    return enriched_routes
