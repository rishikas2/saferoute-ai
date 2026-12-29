import json
import hashlib
import math

from pathlib import Path
from collections import defaultdict, Counter

ROOT = Path(r"D:\SafeRouteAI\data\processed\population")

CRIME_FILE = ROOT / "crime_inventory.json"

POPULATION_FILE = ROOT / "jurisdiction_population_2023.json"

BOUNDARY_FILE = ROOT / "jurisdictions.geojson"

OUTPUT_FILE = ROOT / "crime_normalized_candidates.json"

REFERENCE_YEAR = 2023

CRIME_WEIGHTS = {
    "crime_intensity": 70,
    "crime_category_profile": 15,
    "historical_trend": 15
}


def load_json(path):

    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )


def fingerprint(path):

    with path.open("rb") as file:

        return hashlib.file_digest(
            file, "sha256"
        ).hexdigest()


def positive_number(value):

    if value is None:
        return None

    try:
        number = float(value)
    except (ValueError, TypeError):
        return None

    if not math.isfinite(number) or number <= 0:
        return None

    return number


def observation_key(row):

    return tuple(row[key] for key in (

        "region",
        "parent_area",
        "area_name",
        "spatial_resolution",
        "reporting_year",
        "crime_category"

    ))


crime = load_json(CRIME_FILE)

population_doc = load_json(POPULATION_FILE)

boundaries = load_json(BOUNDARY_FILE)["features"]

assert fingerprint(BOUNDARY_FILE) == (
    population_doc["boundary_file_sha256"]
)

assert len(crime) == 751

assert len(boundaries) == 182

assert sum(CRIME_WEIGHTS.values()) == 100


# Deduplicate statistical observations,
# while retaining source references.

grouped = defaultdict(list)

for row in crime:

    grouped[observation_key(row)].append(row)


unique = []

for key, rows in grouped.items():

    counts = {
        row["registered_cases"]
        for row in rows
    }

    if len(counts) != 1:

        raise ValueError(
            f"Conflicting crime counts: {key}"
        )

    item = dict(rows[0])

    for field in (

        "reported_population",
        "reported_crime_rate"

    ):

        values = {

            float(row[field])

            for row in rows

            if row.get(field) is not None

        }

        if len(values) > 1:

            raise ValueError(
                f"Conflicting {field}: {key}"
            )

        item[field] = (
            next(iter(values))
            if values else None
        )


    item["source_records"] = [

        {
            "dataset_id": row["dataset_id"],
            "record_number": row["record_number"],
            "source_reference": row["source_reference"]
        }

        for row in rows

    ]

    item["scoring_eligible"] = False

    unique.append(item)


assert len(unique) == 724


# Index extracted population estimates.

population_index = defaultdict(list)

for row in population_doc["results"]:

    key = (

        row["region"],
        row["area_name"].strip().casefold()

    )

    population_index[key].append(row)


# Normalize compatible-year candidate observations.
# Historical eligibility remains separate.

normalized = []

for row in unique:

    result = dict(row)

    result.update({

        "worldpop_population": None,

        "worldpop_candidate_rate_per_100k": None,

        "reported_candidate_rate_per_100k": None,

        "published_rate": row.get(
            "reported_crime_rate"
        ),

        "boundary_compatibility_verified": False,

        "scoring_eligible": False

    })


    reported_population = positive_number(
        row.get("reported_population")
    )

    cases = row.get("registered_cases")

    if cases is None or cases < 0:

        raise ValueError(
            f"Invalid crime count: {row}"
        )


    if reported_population is not None:

        result["reported_candidate_rate_per_100k"] = round(

            cases / reported_population * 100000,

            4

        )


    # Do not equate a police station polygon
    # with a subdivision or district.

    if (

        row["spatial_resolution"] == "police_station"

        and row["reporting_year"] == REFERENCE_YEAR

    ):

        key = (

            row["region"],

            row["area_name"].strip().casefold()

        )

        candidates = population_index.get(key, [])

        if len(candidates) == 1:

            candidate = candidates[0]

            pop = positive_number(
                candidate["population_estimate"]
            )

            if pop is not None:

                result["worldpop_population"] = pop

                result[
                    "worldpop_candidate_rate_per_100k"
                ] = round(

                    cases / pop * 100000,

                    4

                )

                result["population_boundary_record"] = {

                    "dataset_id":
                        candidate["dataset_id"],

                    "record_number":
                        candidate["record_number"]

                }

    normalized.append(result)


# Historical case series.
# Counts are not normalized historical rate trends.

series = defaultdict(list)

for row in unique:

    key = tuple(row[field] for field in (

        "region",
        "parent_area",
        "area_name",
        "spatial_resolution",
        "crime_category"

    ))

    series[key].append({

        "year": row["reporting_year"],

        "registered_cases": row["registered_cases"]

    })


history = []

for key, observations in series.items():

    observations.sort(
        key=lambda x: x["year"]
    )

    if len(observations) < 2:
        continue

    history.append({

        "region": key[0],
        "parent_area": key[1],
        "area_name": key[2],
        "spatial_resolution": key[3],
        "crime_category": key[4],

        "observations": observations,

        "trend_type": "registered_case_history",

        "normalized_rate_trend": None,

        "scoring_eligible": False

    })


document = {

    "reference_year": REFERENCE_YEAR,

    "crime_factor_weight_pct": 21.4,

    "internal_weights": CRIME_WEIGHTS,

    "crime_inventory_sha256":
        fingerprint(CRIME_FILE),

    "population_inventory_sha256":
        fingerprint(POPULATION_FILE),

    "boundary_sha256":
        fingerprint(BOUNDARY_FILE),

    "raw_observations": len(crime),

    "unique_observations": len(unique),

    "normalized_candidates": normalized,

    "historical_series": history,

    "historical_compatibility_required": True

}


OUTPUT_FILE.write_text(

    json.dumps(
        document,
        indent=2,
        allow_nan=False
    ),

    encoding="utf-8"

)


print("=" * 60)
print("CRIME PREPROCESSING SUMMARY")
print("=" * 60)

print("Raw observations:", len(crime))

print("Unique observations:", len(unique))

print("Repeated observations:",
      len(crime) - len(unique))

print("Conflicting duplicate counts: 0")

print("Historical series:", len(history))

print("Boundary fingerprint verified: True")

print("Crime weights:", CRIME_WEIGHTS)


worldpop_candidates = [

    row for row in normalized

    if row[
        "worldpop_candidate_rate_per_100k"
    ] is not None

]


print("\nWORLDPOP NORMALIZED CANDIDATES")

for row in worldpop_candidates:

    print({

        "area": row["area_name"],

        "year": row["reporting_year"],

        "cases": row["registered_cases"],

        "population": row["worldpop_population"],

        "rate_per_100k": row[
            "worldpop_candidate_rate_per_100k"
        ]

    })


print("\nWorldPop candidates:",
      len(worldpop_candidates))

print("Output:", OUTPUT_FILE)

assert len(worldpop_candidates) == 18

assert not any(
    row["scoring_eligible"]
    for row in normalized
)

print("\nALL CRIME PREPROCESSING TESTS PASSED")
