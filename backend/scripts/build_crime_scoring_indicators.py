import json
import math

from pathlib import Path
from collections import defaultdict
from statistics import mean


ROOT = Path(r"D:\SafeRouteAI\data\processed\population")

SOURCE = ROOT / "crime_normalized_candidates.json"

DESTINATION = ROOT / "crime_scoring_indicators.json"

YEAR = 2023

WEIGHTS = {
    "crime_intensity": 70,
    "crime_category_profile": 15,
    "historical_trend": 15
}


def load_json(path):
    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )


def number(value):

    if value is None:
        return None

    try:
        value = float(value)
    except (ValueError, TypeError):
        return None

    if not math.isfinite(value) or value < 0:
        return None

    return value


def relative_scores(values):

    n = len(values)

    if n < 3:
        return {}

    scores = {}

    for area, value in values.items():

        lower = sum(
            other < value
            for other in values.values()
        )

        equal = sum(
            other == value
            for other in values.values()
        )

        percentile = (
            lower + 0.5 * equal
        ) / n

        scores[area] = round(
            100 * (1 - percentile),
            4
        )

    return scores


def combine_components(components):

    contribution = 0.0
    coverage = 0.0

    for name, weight in WEIGHTS.items():

        component = components.get(name, {})

        score = component.get("score")

        fraction = component.get(
            "assessed_fraction", 0
        )

        if score is None:
            continue

        if not 0 <= score <= 100:
            raise ValueError("Invalid component score")

        if not 0 <= fraction <= 1:
            raise ValueError("Invalid coverage")

        contribution += (
            weight * fraction * score / 100
        )

        coverage += weight * fraction

    return {

        "experimental_crime_score": (
            round(
                100 * contribution / coverage,
                4
            )
            if coverage > 0 else None
        ),

        "experimental_component_coverage_pct":
            round(coverage, 4),

        "experimental_assessed_contribution":
            round(contribution, 4),

        "verified_crime_score": None,

        "verified_coverage_pct": 0.0,

        "scoring_eligible": False

    }


document = load_json(SOURCE)

observations = document["normalized_candidates"]

history = document["historical_series"]

assert len(observations) == 724

assert sum(WEIGHTS.values()) == 100


# --------------------------------------------------
# CRIME INTENSITY
# Keep different geographical levels and definitions
# in separate comparison groups.
# --------------------------------------------------

groups = defaultdict(dict)

for row in observations:

    if row["reporting_year"] != YEAR:
        continue

    region = row["region"]

    resolution = row["spatial_resolution"]

    category = row["crime_category"]

    area = row["area_name"]

    rate = None

    if (

        region == "cuttack"

        and resolution == "police_station"

        and category == "all_registered_cases"

    ):

        rate = number(
            row["worldpop_candidate_rate_per_100k"]
        )

        method = "worldpop_candidate_population"

    elif (

        region == "chennai"

        and resolution == "district_or_city"

        and category == "total_ipc_sll"

    ):

        rate = number(
            row["published_rate"]
        )

        method = "published_historical_rate"

    else:
        continue

    if rate is None:
        continue

    key = (
        region,
        resolution,
        category,
        method
    )

    if area in groups[key]:
        raise ValueError(
            f"Duplicate area: {area}"
        )

    groups[key][area] = rate


# --------------------------------------------------
# CHENNAI CATEGORY PROFILE
# Compare individual categories with compatible peers.
# Do not sum overlapping crime counts.
# --------------------------------------------------

CATEGORY_SET = {

    "murder",
    "attempted_murder",
    "grievous_hurt",
    "kidnapping_abduction",
    "robbery",
    "dacoity",
    "burglary",
    "theft"

}

populations = {}

for row in observations:

    if (

        row["region"] == "chennai"

        and row["reporting_year"] == YEAR

        and row["spatial_resolution"] ==
            "district_or_city"

        and row["crime_category"] ==
            "total_ipc_sll"

    ):

        population = number(
            row["reported_population"]
        )

        if population and population > 0:

            populations[row["area_name"]] = population


category_rates = defaultdict(dict)

for row in observations:

    if (

        row["region"] != "chennai"

        or row["reporting_year"] != YEAR

        or row["spatial_resolution"] !=
            "district_or_city"

        or row["crime_category"] not in CATEGORY_SET

    ):
        continue

    area = row["area_name"]

    population = populations.get(area)

    cases = number(row["registered_cases"])

    if population is None or cases is None:
        continue

    category_rates[
        row["crime_category"]
    ][area] = cases / population * 100000


category_scores = defaultdict(dict)

for category, values in category_rates.items():

    # Use the same six-area peer group.
    # Incomplete groups are not scored.

    if set(values) != set(populations):
        continue

    for area, score in relative_scores(values).items():

        category_scores[area][category] = score


# --------------------------------------------------
# BUILD PRECOMPUTED INDICATORS
# --------------------------------------------------

indicators = []

for key, rates in sorted(groups.items()):

    region, resolution, category, method = key

    intensity_scores = relative_scores(rates)

    for area, score in intensity_scores.items():

        components = {

            "crime_intensity": {

                "score": score,

                "assessed_fraction": 1.0,

                "rate_per_100k": rates[area],

                "peer_count": len(rates),

                "method": method

            },

            "crime_category_profile": {

                "score": None,

                "assessed_fraction": 0.0

            },

            "historical_trend": {

                "score": None,

                "assessed_fraction": 0.0,

                "reason":

                    "Compatible historical population "
                    "and boundary series not verified"

            }

        }

        if region == "chennai":

            available = category_scores.get(
                area, {}
            )

            if available:

                components[
                    "crime_category_profile"
                ] = {

                    "score": round(
                        mean(available.values()),
                        4
                    ),

                    "assessed_fraction": (
                        len(available)
                        / len(CATEGORY_SET)
                    ),

                    "category_scores": available,

                    "method":
                        "mean_category_percentiles"

                }


        item = {

            "region": region,

            "area_name": area,

            "spatial_resolution": resolution,

            "reference_year": YEAR,

            "intensity_category": category,

            "evidence_status": "experimental",

            "historical_boundary_verified": False,

            "components": components

        }

        item.update(
            combine_components(components)
        )

        indicators.append(item)


# --------------------------------------------------
# VALIDATION
# --------------------------------------------------

assert relative_scores({

    "low": 100,
    "middle": 200,
    "high": 300

}) == {

    "low": 83.3333,
    "middle": 50.0,
    "high": 16.6667

}

assert relative_scores({

    "a": 100,
    "b": 100,
    "c": 100

}) == {

    "a": 50.0,
    "b": 50.0,
    "c": 50.0

}

assert combine_components({

    "crime_intensity": {

        "score": 80,

        "assessed_fraction": 1.0

    }

})["experimental_component_coverage_pct"] == 70


assert len([

    item for item in indicators

    if item["region"] == "chennai"

]) == 6


assert len([

    item for item in indicators

    if item["region"] == "cuttack"

]) == 18


assert not any(

    item["scoring_eligible"]

    for item in indicators

)


output = {

    "reference_year": YEAR,

    "crime_factor_weight_pct": 21.4,

    "internal_weights": WEIGHTS,

    "production_scoring_enabled": False,

    "experimental_indicators": indicators,

    "category_observations": observations,

    "historical_series": history,

    "limitations": [

        "Relative historical registered crime index",

        "Not a probability of victimization",

        "Historical geographical compatibility "
        "requires verification",

        "Different statistical reporting levels "
        "must not be treated as interchangeable"

    ]

}


DESTINATION.write_text(

    json.dumps(
        output,
        indent=2,
        allow_nan=False
    ),

    encoding="utf-8"

)


print("=" * 60)

print("CRIME SCORING INDICATORS")

print("=" * 60)


for region in ("chennai", "cuttack"):

    print("\nREGION:", region.upper())

    items = [

        item for item in indicators

        if item["region"] == region

    ]

    for item in items:

        print({

            "area": item["area_name"],

            "crime_intensity":

                item["components"][
                    "crime_intensity"
                ]["score"],

            "category_score":

                item["components"][
                    "crime_category_profile"
                ]["score"],

            "trend_score":

                item["components"][
                    "historical_trend"
                ]["score"],

            "experimental_score":

                item["experimental_crime_score"],

            "component_coverage":

                item[
                    "experimental_component_coverage_pct"
                ]

        })


print("\nCHENNAI INDICATORS: 6")

print("CUTTACK INDICATORS: 18")

print("HISTORICAL SERIES RETAINED:", len(history))

print("PRODUCTION SCORING ELIGIBLE: 0")

print("OUTPUT:", DESTINATION)

print("\nALL CRIME INDICATOR TESTS PASSED")
