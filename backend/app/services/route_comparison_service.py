import math


MINIMUM_COVERAGE_PCT = 60.0


def compare_route_assessments(assessments):

    if not isinstance(assessments, list):
        raise ValueError("Expected a list of assessments")

    candidates = []
    unavailable = []

    for index, assessment in enumerate(assessments):

        if not assessment:

            unavailable.append(index)
            continue

        if assessment.get("status") != "provisional":

            unavailable.append(index)
            continue

        coverage = float(
            assessment["evidence_coverage_pct"]
        )

        bounds = assessment["possible_score_range"]

        lower = float(bounds["minimum"])
        upper = float(bounds["maximum"])

        score = float(assessment["safety_score"])

        if not all(map(
            math.isfinite,
            [coverage, lower, upper, score]
        )):
            raise ValueError("Non-finite assessment")

        if not 0 <= lower <= upper <= 100:
            raise ValueError("Invalid score range")

        if not 0 <= score <= 100:
            raise ValueError("Invalid score")

        if not MINIMUM_COVERAGE_PCT <= coverage <= 100:

            unavailable.append(index)
            continue

        candidates.append({

            "route_index": index,

            "provisional_score": score,

            "evidence_coverage_pct": coverage,

            "minimum_possible_score": lower,

            "maximum_possible_score": upper

        })

    result = {

        "status": "insufficient_comparison_evidence",

        "preferred_route_index": None,

        "assessed_routes": candidates,

        "unassessed_route_indices": unavailable,

        "evidence_order": [],

        "reason": "",

        "is_validated_safety_ranking": False

    }

    if len(assessments) < 2:

        result["status"] = "no_alternative_routes"

        result["reason"] = (
            "At least two routes are needed for comparison"
        )

        return result

    if unavailable or len(candidates) < 2:

        result["reason"] = (
            "One or more alternatives have "
            "insufficient assessment evidence"
        )

        return result

    ordered = sorted(

        candidates,

        key=lambda candidate: (

            -candidate["minimum_possible_score"],

            -candidate["evidence_coverage_pct"],

            candidate["route_index"]

        )

    )

    result["evidence_order"] = [

        item["route_index"]

        for item in ordered

    ]

    strongest = ordered[0]

    other_upper_bounds = [

        item["maximum_possible_score"]

        for item in ordered[1:]

    ]

    if strongest["minimum_possible_score"] > (
        max(other_upper_bounds) + 0.02
    ):

        result["status"] = "distinct_evidence_preference"

        result["preferred_route_index"] = (
            strongest["route_index"]
        )

        result["reason"] = (
            "This route has a stronger assessment "
            "under the current scoring assumptions"
        )

    else:

        result["status"] = "overlapping_score_ranges"

        result["reason"] = (
            "Available evidence does not establish "
            "a clear safety assessment preference"
        )

    return result
