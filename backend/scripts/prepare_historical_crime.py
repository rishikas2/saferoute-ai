import json
import re

from pathlib import Path
from collections import defaultdict, Counter

ROOT = Path(r"D:\SafeRouteAI\data\processed\population")


def load(name):

    return json.loads(

        (ROOT / name).read_text(
            encoding="utf-8-sig"
        )

    )


def normalize(name):

    return re.sub(
        r"[^a-z0-9]",
        "",
        name.casefold()
    )


def station_name(name):

    name = re.sub(
        r"^[A-Z]\d+\s+",
        "",
        name.strip()
    )

    name = re.sub(
        r"\s+PS$",
        "",
        name,
        flags=re.I
    )

    return normalize(name)


source = load(
    "crime_normalized_candidates.json"
)

crosswalk = load(
    "crime_jurisdiction_crosswalk.json"
)["crosswalk"]

population = load(
    "jurisdiction_population_2023.json"
)["results"]

observations = source["normalized_candidates"]

history = source["historical_series"]

assert len(observations) == 724
assert len(history) == 54
assert len(crosswalk) == 182


# -------------------------------------------------
# HISTORICAL REGISTERED CRIME COUNT TRENDS
# -------------------------------------------------

trends = []

for series in history:

    records = sorted(

        series["observations"],

        key=lambda item: item["year"]

    )

    changes = []

    for previous, current in zip(
        records, records[1:]
    ):

        years = (
            current["year"] - previous["year"]
        )

        old = previous["registered_cases"]

        new = current["registered_cases"]

        change = None

        if old > 0 and years == 1:

            change = round(

                100 * (new - old) / old,

                4

            )

        changes.append({

            "from_year": previous["year"],

            "to_year": current["year"],

            "previous_cases": old,

            "current_cases": new,

            "count_change": new - old,

            "year_on_year_change_pct": change

        })


    recent = [

        row for row in changes

        if row["to_year"] == 2023

        and row["year_on_year_change_pct"]
            is not None

    ]

    latest_change = (

        recent[-1]["year_on_year_change_pct"]

        if recent else None

    )

    trends.append({

        **series,

        "yearly_changes": changes,

        "latest_count_change_pct": latest_change,

        "normalized_rate_trend": None,

        "historical_trend_score": None,

        "scoring_eligible": False,

        "assessment_type":

            "descriptive_registered_case_trend"

    })


# -------------------------------------------------
# CHENNAI SUBDIVISION INVENTORY
# -------------------------------------------------

subdivisions = defaultdict(list)

for row in observations:

    if (

        row["region"] == "chennai"

        and row["spatial_resolution"]
            == "police_subdivision"

        and row["reporting_year"] == 2023

    ):

        key = (

            row["parent_area"],

            row["area_name"]

        )

        subdivisions[key].append(row)


assert len(subdivisions) == 64


population_index = {

    (
        row["dataset_id"],
        row["record_number"]
    ): row

    for row in population

}


# Explicit spelling aliases only.
# A name match does not establish membership.

ALIASES = {

    "guduvancheri": "guduvanchery",

    "poonamalle": "poonamallee",

    "sriperumbuthur": "sriperumbudur",

    "mamallapuram": "mamalapuram",

    "thiruvottiyur": "thiruvotriur"

}


subdivision_candidates = []

for (parent, name), rows in sorted(
    subdivisions.items()
):

    expected_name = normalize(name)

    candidates = []

    for jurisdiction in crosswalk:

        if jurisdiction["region"] != "chennai":
            continue

        if jurisdiction["mapping_status"] == (
            "conflicting_station_identity"
        ):
            continue

        station = station_name(
            jurisdiction["jurisdiction_name"]
        )

        station = ALIASES.get(
            station, station
        )

        if station != expected_name:
            continue

        broader = jurisdiction["reporting_area"]

        if (

            broader is not None

            and normalize(broader)
                != normalize(parent)

        ):
            continue


        key = (

            jurisdiction["dataset_id"],

            jurisdiction["record_number"]

        )

        pop = population_index.get(
            key, {}
        )

        candidates.append({

            "dataset_id": key[0],

            "record_number": key[1],

            "station_name":
                jurisdiction["jurisdiction_name"],

            "station_population_estimate":
                pop.get("population_estimate"),

            "membership_verified": False,

            "match_basis":
                "Name-based review candidate"

        })


    category_counts = {

        row["crime_category"]:
            row["registered_cases"]

        for row in rows

    }

    assert len(category_counts) == 6

    subdivision_candidates.append({

        "parent_area": parent,

        "subdivision": name,

        "reference_year": 2023,

        "crime_categories": category_counts,

        "candidate_stations": candidates,

        "complete_membership_verified": False,

        "subdivision_population": None,

        "normalized_crime_rates": None,

        "scoring_eligible": False

    })


# -------------------------------------------------
# SAVE PROCESSED OUTPUTS
# -------------------------------------------------

(ROOT / "historical_crime_trends.json").write_text(

    json.dumps(

        {

            "series_count": len(trends),

            "trends": trends

        },

        indent=2,

        allow_nan=False

    ),

    encoding="utf-8"

)


(ROOT / "chennai_subdivision_candidates.json").write_text(

    json.dumps(

        {

            "reference_year": 2023,

            "subdivision_count":
                len(subdivision_candidates),

            "subdivisions":
                subdivision_candidates

        },

        indent=2,

        allow_nan=False

    ),

    encoding="utf-8"

)


print("=" * 60)
print("HISTORICAL TREND PROCESSING")
print("=" * 60)

print("Historical series:", len(trends))

print("Series by region:", dict(Counter(

    row["region"] for row in trends

)))

print("\nAVAILABLE 2022-2023 COUNT CHANGES")

for row in trends:

    if row["latest_count_change_pct"] is None:
        continue

    print({

        "region": row["region"],

        "area": row["area_name"],

        "category": row["crime_category"],

        "change_pct":
            row["latest_count_change_pct"]

    })


print("\n" + "=" * 60)
print("CHENNAI SUBDIVISION CANDIDATES")
print("=" * 60)

print("Total subdivisions:",
      len(subdivision_candidates))

for row in subdivision_candidates:

    print({

        "parent": row["parent_area"],

        "subdivision": row["subdivision"],

        "candidate_stations": [

            item["station_name"]

            for item in row["candidate_stations"]

        ],

        "crime_categories":
            len(row["crime_categories"])

    })


print("\nSubdivisions with name matches:", sum(

    bool(row["candidate_stations"])

    for row in subdivision_candidates

))

print("Verified subdivision populations: 0")

print("Verified normalized trends: 0")

print("\nHISTORICAL DATA PROCESSING COMPLETE")
