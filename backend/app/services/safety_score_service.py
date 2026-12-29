import math


from app.core.safety_config import (
    SAFETY_MODEL_VERSION as MODEL_VERSION
)

from app.services.time_scoring_service import adjust_lighting_for_time

MINIMUM_COVERAGE_PCT = 60.0


FACTOR_NAMES = (

    "crime_history",

    "street_lighting",

    "pedestrian_infrastructure",

    "public_activity",

    "essential_services",

    "community_reports"

)


def percentage(value):

    value = float(value)

    if not math.isfinite(value):
        raise ValueError("Non-finite percentage")

    if not 0 <= value <= 100:
        raise ValueError("Percentage outside valid range")

    return value


def unknown_factor(reason):

    return {

        "score": None,

        "coverage_pct": 0.0,

        "reason": reason

    }


def evidence_factor(
    positive_pct=0,
    partial_pct=0,
    negative_pct=0,
    reason=""
):

    positive = percentage(positive_pct)

    partial = percentage(partial_pct)

    negative = percentage(negative_pct)

    known = positive + partial + negative

    if known > 100.01:

        raise ValueError(
            "Evidence categories overlap or exceed route length"
        )

    if known == 0:

        return unknown_factor(reason)

    score = (

        100 * (positive + 0.5 * partial)
        / known

    )

    return {

        "score": min(100.0, score),

        "coverage_pct": min(100.0, known),

        "positive_evidence_pct": positive,

        "partial_evidence_pct": partial,

        "negative_evidence_pct": negative,

        "reason": reason

    }


def assess_lighting(evidence=None):

    if not evidence:

        return unknown_factor(
            "Reliable road lighting evidence unavailable"
        )

    return evidence_factor(

        positive_pct=evidence.get("lit_pct", 0),

        partial_pct=evidence.get("limited_pct", 0),

        negative_pct=evidence.get("unlit_pct", 0),

        reason=(
            "Road lighting attributes and nearby mapped lamp proxies; "
            "actual lamp operation unverified"
        )

    )


def assess_pedestrian(evidence=None):

    if not evidence:

        return unknown_factor(
            "Pedestrian infrastructure evidence unavailable"
        )

    return evidence_factor(

        positive_pct=evidence.get("supported_pct", 0),

        partial_pct=evidence.get("partial_pct", 0),

        negative_pct=evidence.get("unsupported_pct", 0),

        reason=(
            "Mapped pedestrian infrastructure; "
            "actual walking conditions unverified"
        )

    )



def assess_activity(result=None):

    if not result or result.get("status") != "evaluated":

        return unknown_factor(
            "Public activity assessment unavailable"
        )

    metrics = result.get("metrics") or {}

    coverage = metrics.get(
        "graded_activity_coverage_pct"
    )

    index = metrics.get(
        "activity_proximity_index"
    )

    if coverage is None or index is None:

        return unknown_factor(
            "Graded mapped activity evidence unavailable"
        )

    coverage = percentage(coverage)
    index = percentage(index)

    if coverage == 0:

        return unknown_factor(
            "No mapped activity proximity evidence"
        )

    return {

        "score": index,

        "coverage_pct": coverage,

        "mapped_activity_proximity_pct":

            metrics.get("mapped_activity_proximity_pct"),

        "longest_evidence_gap_m":

            metrics.get("longest_activity_evidence_gap_m"),

        "actual_public_presence_verified": False,

        "reason": (

            "Distance-based mapped activity index; "

            "opening status and actual public presence "

            "remain unverified"

        )

    }



def assess_services(result=None):

    if not result or result.get("status") != "evaluated":

        return unknown_factor(
            "Essential-service assessment unavailable"
        )

    metrics = result.get("metrics") or {}
    categories = metrics.get("categories") or {}

    service_types = (

        "hospital",
        "police",
        "pharmacy"

    )

    total_coverage = 0.0
    total_contribution = 0.0

    category_details = {}
    category_coverage = {}

    for category in service_types:

        details = categories.get(category) or {}

        coverage = details.get(
            "graded_service_coverage_pct"
        )

        index = details.get(
            "service_proximity_index"
        )

        if coverage is None or index is None:

            coverage = 0.0
            index = None

        else:

            coverage = percentage(coverage)
            index = percentage(index)

            if coverage == 0:
                index = None

        if index is not None:

            total_coverage += coverage

            total_contribution += (
                coverage * index / 100
            )

        category_coverage[category] = coverage

        category_details[category] = {

            "proximity_index": index,

            "coverage_pct": coverage,

            "mapped_distribution_index":

                details.get("mapped_distribution_index"),

            "longest_evidence_gap_m":

                details.get("longest_evidence_gap_m"),

            "minimum_sample_distance_m":

                details.get("minimum_sample_distance_m")

        }

    average_coverage = (
        total_coverage / len(service_types)
    )

    if total_coverage > 0:

        factor = {

            "score": percentage(

                100 * total_contribution
                / total_coverage

            ),

            "coverage_pct": average_coverage,

            "reason": (

                "Distance-weighted hospital, police and "
                "pharmacy proximity and distribution; "
                "operating status remains unverified"

            )

        }

    else:

        factor = unknown_factor(
            "No usable mapped essential-service evidence"
        )

    factor["category_coverage_pct"] = category_coverage

    factor["category_details"] = category_details

    factor["mapped_service_distribution_index"] = round(

        total_contribution / len(service_types),

        4

    )

    factor["operational_availability_verified"] = False

    factor["emergency_accessibility_verified"] = False

    return factor


def coverage_level(coverage):

    if coverage >= 90:
        return "high"

    if coverage >= 75:
        return "moderate"

    if coverage >= 60:
        return "limited"

    return "insufficient"


def combine_factors(factors, weights):

    if set(weights) != set(FACTOR_NAMES):

        raise ValueError("Unexpected factor weights")

    if set(factors) != set(FACTOR_NAMES):

        raise ValueError("Unexpected safety factors")

    weights = {

        key: percentage(value)

        for key, value in weights.items()

    }

    if not math.isclose(

        sum(weights.values()),

        100.0,

        abs_tol=1e-9

    ):

        raise ValueError("Weights must total 100")

    assessed_weight = 0.0

    assessed_contribution = 0.0

    breakdown = {}

    for name in FACTOR_NAMES:

        factor = factors[name]

        weight = weights[name]

        coverage = percentage(

            factor["coverage_pct"]

        )

        score = factor.get("score")

        if coverage == 0:

            if score is not None:

                raise ValueError(
                    "Unknown factor cannot have a score"
                )

            contribution = 0.0

        else:

            if score is None:

                raise ValueError(
                    "Assessed factor requires a score"
                )

            score = percentage(score)

            contribution = (

                weight * coverage * score

                / 10000

            )

        known_weight = (

            weight * coverage / 100

        )

        assessed_weight += known_weight

        assessed_contribution += contribution

        breakdown[name] = {

            **factor,

            "weight_pct": weight,

            "assessed_weight":
                round(known_weight, 4),

            "weighted_contribution":
                round(contribution, 4)

        }

    assessed_weight = min(
        100.0, assessed_weight
    )

    missing_weight = max(

        0.0,

        100.0 - assessed_weight

    )

    provisional = (

        100 * assessed_contribution
        / assessed_weight

        if assessed_weight > 0

        else None

    )

    publish_score = (

        assessed_weight + 1e-9

        >= MINIMUM_COVERAGE_PCT

    )

    return {

        "model_version": MODEL_VERSION,

        "status":

            "provisional"

            if publish_score

            else "insufficient_evidence",

        "safety_score":

            round(provisional, 2)

            if publish_score

            else None,

        "assessed_evidence_score": ((round(100 * (assessed_contribution) / (assessed_weight), 2) if (assessed_weight) > 0 else None)),
        "evidence_adjusted_index": ((round(max(0, min(100, (assessed_contribution) + 0.5 * (100 - (assessed_weight)))), 2) if (assessed_weight) > 0 else None)),
        "evidence_coverage_pct":

            round(assessed_weight, 2),

        "coverage_level":

            coverage_level(assessed_weight),

        "unassessed_weight_pct":

            round(missing_weight, 2),

        "assessed_contribution":

            round(assessed_contribution, 2),

        "possible_score_range": {

            "minimum":

                round(assessed_contribution, 2),

            "maximum":

                round(
                    min(
                        100.0,
                        assessed_contribution
                        + missing_weight
                    ),
                    2
                )

        },

        "factors": breakdown,

        "is_validated_safety_probability": False

    }


def build_safety_score(

    weights,

    lighting_evidence=None,

    pedestrian_evidence=None,

    public_activity=None,

    essential_services=None,

    time_context=None,
    lighting_segments=None

):

    factors = {

        "crime_history":

            unknown_factor(

                "Historical geographical compatibility "
                "and normalization not verified"

            ),

        "street_lighting":

            adjust_lighting_for_time(

                assess_lighting(lighting_evidence),

                lighting_segments,

                time_context

            ),

        "pedestrian_infrastructure":

            assess_pedestrian(pedestrian_evidence),

        "public_activity":

            assess_activity(public_activity),

        "essential_services":

            assess_services(essential_services),

        "community_reports":

            unknown_factor(

                "Verified community reports unavailable"

            )

    }

    result = combine_factors(

        factors, weights

    )

    warnings = [

        "This is an experimental evidence-based assessment.",

        "Crime history remains unassessed.",

        "Missing reports do not establish safety.",

        "Mapped services do not guarantee emergency assistance."

    ]

    if time_context:

        phases = set(

            time_context.get(
                "phases_encountered", []
            )

        )

        departure = time_context.get("departure") or {}

        if departure.get("daylight_phase"):

            phases.add(
                departure["daylight_phase"]
            )

        if phases.intersection({

            "night", "twilight"

        }):

            warnings.append(

                "Journey includes reduced daylight. "
                "Artificial lighting is particularly relevant."

            )

            if factors["street_lighting"][
                "coverage_pct"
            ] < 100:

                warnings.append(

                    "Lighting conditions are not fully assessed."

                )

    result["time_context"] = time_context

    result["warnings"] = warnings

    return result
