import math
import logging

from app.services.crime_indicator_service import (
    assess_route_crime_indicators
)

logger = logging.getLogger(__name__)

CRIME_WEIGHT = 21.4


def combine_experimental_evidence(
    assessment,
    crime
):

    result = {

        "status": "unavailable",

        "evidence_adjusted_index": None,

        "evidence_coverage_pct": 0.0,

        "crime_factor_weight_pct": CRIME_WEIGHT,

        "crime_coverage_added_pct_points": 0.0,

        "experimental_only": True,

        "production_scoring_enabled": False

    }

    crime_score = crime.get(
        "experimental_crime_score"
    )

    crime_coverage = crime.get(
        "experimental_coverage_pct", 0
    )

    if crime_score is None or crime_coverage <= 0:
        return result

    factors = assessment.get("factors", {})

    crime_factor = None

    if isinstance(factors, dict):
        crime_factor = factors.get("crime_history")

    # Prevent counting the crime factor twice.
    if not isinstance(crime_factor, dict):
        result["status"] = "crime_factor_not_identified"
        return result

    if crime_factor.get("coverage_pct") != 0:

        result["status"] = (
            "existing_crime_evidence_present"
        )

        return result

    base_coverage = float(
        assessment.get("evidence_coverage_pct", 0)
    )

    base_score = assessment.get(
        "assessed_evidence_score"
    )

    crime_score = float(crime_score)

    crime_coverage = float(crime_coverage)

    values = [
        base_coverage,
        crime_score,
        crime_coverage
    ]

    if not all(
        math.isfinite(x) and 0 <= x <= 100
        for x in values
    ):
        raise ValueError("Invalid evidence values")

    if base_coverage > 0:

        if base_score is None:
            return result

        base_score = float(base_score)

        if not (
            math.isfinite(base_score)
            and 0 <= base_score <= 100
        ):
            raise ValueError("Invalid base score")

        base_contribution = (
            base_score * base_coverage / 100
        )

    else:

        base_contribution = 0.0

    added_coverage = (
        CRIME_WEIGHT * crime_coverage / 100
    )

    added_contribution = (
        added_coverage * crime_score / 100
    )

    total_coverage = (
        base_coverage + added_coverage
    )

    if total_coverage > 100.02:

        raise ValueError(
            "Combined evidence exceeds 100%"
        )

    total_coverage = min(
        total_coverage, 100
    )

    total_contribution = (
        base_contribution
        + added_contribution
    )

    adjusted_index = (

        total_contribution

        + 0.5 * (100 - total_coverage)

    )

    result.update({

        "status": "experimental_evaluated",

        "evidence_adjusted_index": round(
            max(0, min(100, adjusted_index)), 2
        ),

        "evidence_coverage_pct": round(
            total_coverage, 2
        ),

        "assessed_evidence_score": round(
            100 * total_contribution
            / total_coverage,
            2
        ),

        "crime_coverage_added_pct_points": round(
            added_coverage, 4
        ),

        "experimental_crime_score": crime_score,

        "experimental_crime_coverage_pct":
            crime_coverage,

        "limitations": [

            "Includes unverified historical "
            "crime indicators",

            "Not a validated personal safety "
            "probability",

            "For experimental evaluation only"

        ]

    })

    return result


def attach_experimental_crime(
    assessment,
    geometry
):

    try:

        crime = assess_route_crime_indicators(
            geometry
        )

        combined = combine_experimental_evidence(
            assessment,
            crime
        )

        assessment[
            "experimental_crime_assessment"
        ] = crime

        assessment[
            "experimental_safety_assessment"
        ] = combined

    except Exception as exc:

        logger.warning(

            "Experimental crime assessment failed: %s",

            type(exc).__name__

        )

        assessment[
            "experimental_crime_assessment"
        ] = {

            "status": "unavailable",

            "experimental_crime_score": None,

            "experimental_coverage_pct": 0.0

        }

        assessment[
            "experimental_safety_assessment"
        ] = {

            "status": "unavailable",

            "experimental_only": True,

            "production_scoring_enabled": False

        }

    return assessment
