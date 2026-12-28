import math


LIGHTING_GRADES = {

    "daylight": {
        "lit_pct": 100,
        "limited_pct": 75,
        "unlit_pct": 50
    },

    "twilight": {
        "lit_pct": 100,
        "limited_pct": 60,
        "unlit_pct": 25
    },

    "night": {
        "lit_pct": 100,
        "limited_pct": 50,
        "unlit_pct": 0
    }

}


def normalize_segments(segments):

    if not segments:
        raise ValueError("Missing route segments")

    total = float(segments[-1]["end_m"])

    if not math.isfinite(total) or total <= 0:
        raise ValueError("Invalid route length")

    normalized = []

    previous_end = 0.0

    for segment in segments:

        start = float(segment["start_m"])
        end = float(segment["end_m"])

        if not all(map(math.isfinite, [start, end])):
            raise ValueError("Invalid segment distances")

        if abs(start - previous_end) > 0.03:
            raise ValueError("Non-contiguous segments")

        if end <= start:
            raise ValueError("Invalid segment length")

        normalized.append({

            "start": previous_end / total,

            "end": end / total,

            "data": segment

        })

        previous_end = end

    return normalized, total


def adjust_lighting_for_time(
    factor,
    lighting_segments=None,
    time_context=None
):

    result = dict(factor)

    result["time_adjustment_applied"] = False

    result["baseline_score"] = factor.get("score")

    if factor.get("score") is None:

        result["time_adjustment_reason"] = (
            "Lighting evidence unavailable"
        )

        return result

    if (
        not time_context
        or time_context.get("status") != "evaluated"
        or not lighting_segments
    ):

        result["time_adjustment_reason"] = (
            "Route timing or segment evidence unavailable"
        )

        return result

    try:

        lighting, lighting_length = normalize_segments(
            lighting_segments
        )

        timing, timing_length = normalize_segments(
            time_context.get("segments")
        )

        tolerance = max(
            2.0,
            lighting_length * 0.01
        )

        if abs(
            lighting_length - timing_length
        ) > tolerance:

            raise ValueError(
                "Route segment lengths do not agree"
            )

        known = 0.0
        contribution = 0.0

        phase_coverage = {

            "daylight": 0.0,
            "twilight": 0.0,
            "night": 0.0

        }

        i = 0
        j = 0

        while i < len(lighting) and j < len(timing):

            road = lighting[i]
            time = timing[j]

            overlap = max(

                0.0,

                min(road["end"], time["end"])

                - max(road["start"], time["start"])

            )

            if overlap > 0:

                phase = time["data"]["daylight_phase"]

                if phase not in LIGHTING_GRADES:
                    raise ValueError("Unknown daylight phase")

                evidence = road["data"]["lighting_evidence"]

                grades = LIGHTING_GRADES[phase]

                values = {

                    key: float(evidence[key])

                    for key in grades

                }

                if any(

                    not math.isfinite(value)

                    or not 0 <= value <= 100

                    for value in values.values()

                ):

                    raise ValueError("Invalid lighting evidence")

                if sum(values.values()) > 100.01:

                    raise ValueError("Overlapping lighting evidence")

                for key, grade in grades.items():

                    assessed = overlap * values[key]

                    known += assessed

                    contribution += assessed * grade

                    phase_coverage[phase] += assessed

            if road["end"] <= time["end"]:
                i += 1

            if time["end"] <= road["end"]:
                j += 1

        if known <= 0:
            return result

        if abs(
            known - float(factor["coverage_pct"])
        ) > 0.1:

            raise ValueError(
                "Segment coverage differs from route coverage"
            )

        result["score"] = round(

            max(
                0.0,
                min(100.0, contribution / known)
            ),

            4

        )

        result["time_adjustment_applied"] = True

        result["time_adjustment_reason"] = (
            "Lighting evidence interpreted according to "
            "estimated daylight conditions"
        )

        result["assessed_phase_coverage_pct"] = {

            phase: round(value, 4)

            for phase, value in phase_coverage.items()

        }

        result["reason"] += (
            "; time-adjusted using estimated solar conditions"
        )

        return result

    except (ValueError, KeyError, TypeError, OverflowError):

        result["time_adjustment_reason"] = (
            "Segment timing could not be reliably aligned"
        )

        return result
