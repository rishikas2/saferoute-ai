import json
import hashlib
import re

from pathlib import Path
from collections import Counter, defaultdict

ROOT = Path(r"D:\SafeRouteAI\data\processed\population")

INDICATORS = ROOT / "crime_scoring_indicators.json"

BOUNDARIES = ROOT / "jurisdictions.geojson"

POPULATION = ROOT / "jurisdiction_population_2023.json"

OUTPUT = ROOT / "crime_jurisdiction_crosswalk.json"


def load(path):

    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )


def fingerprint(path):

    with path.open("rb") as file:

        return hashlib.file_digest(
            file, "sha256"
        ).hexdigest()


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


document = load(INDICATORS)

features = load(BOUNDARIES)["features"]

population = load(POPULATION)

indicators = document["experimental_indicators"]

assert len(features) == 182

assert len(indicators) == 24

assert document["internal_weights"] == {
    "crime_intensity": 70,
    "crime_category_profile": 15,
    "historical_trend": 15
}

assert fingerprint(BOUNDARIES) == (
    population["boundary_file_sha256"]
)

assert not any(
    row["scoring_eligible"]
    for row in indicators
)


# Explicit candidate administrative memberships.
# Do not infer subdivision membership.

TAMBARAM = {

    "maraimalainagar",
    "guduvancheri",
    "kelambakkam",
    "thalambur",
    "otteri",
    "tambaram",
    "chrompet",
    "pallavaram",
    "selaiyur",
    "chitlapakkam",
    "peerkankaranai",
    "kundrathur",
    "shankarnagar",
    "pallikaranai",
    "kannaginagar",
    "chemanchery",
    "kanathur"

}

AVADI = {

    "ambattur",
    "ambatturestate",
    "avadi",
    "avaditankfactory",
    "pattabiram",
    "poonamalle",
    "redhills",
    "manali",
    "manalinewtown",
    "sathangadu",
    "ennore",
    "mmcolony",
    "mangadu",
    "nazarathpet",
    "muthapudupet",
    "korattur",
    "thiruverkadu",
    "srmc",
    "thirumullaivoyal",
    "thirunindravur"

}

# Limited central Chennai candidates.
# Do not automatically assign all civil-district
# Chennai polygons to Greater Chennai Police.

CHENNAI = {

    "nungambakkam",
    "egmore",
    "thousandlight",
    "chindadiripet",
    "triplicane",
    "mylapore",
    "teynampet",
    "royapettah",
    "vepery",
    "kilpauk",
    "chetpet",
    "choolaimedu"

}

assert not TAMBARAM.intersection(AVADI)

assert not TAMBARAM.intersection(CHENNAI)

assert not AVADI.intersection(CHENNAI)


# Exclude known station-identity conflicts.

CONFLICTING_NAMES = {

    "C5 Kothavalchavadi PS",
    "K10 Koyambedu PS",
    "K4 Anna Nagar PS",
    "MANIMANGALAM"

}

index = {}

for row in indicators:

    key = (

        row["region"],

        normalize(row["area_name"]),

        row["spatial_resolution"]

    )

    assert key not in index

    index[key] = row


crosswalk = []

for feature in features:

    props = feature["properties"]

    region = props["region"]

    area = props["area_name"]

    key_name = station_name(area)

    item = {

        "dataset_id": props["dataset_id"],

        "record_number": props["record_number"],

        "region": region,

        "jurisdiction_name": area,

        "reporting_area": None,

        "reporting_resolution": None,

        "reference_year": 2023,

        "mapping_status": "unmapped",

        "historical_boundary_verified": False,

        "scoring_eligible": False,

        "experimental_indicator": None

    }

    indicator = None

    if region == "cuttack":

        indicator = index.get((

            region,

            normalize(area),

            "police_station"

        ))

        if indicator is not None:

            item["mapping_status"] = (
                "experimental_station_identity"
            )

            item["mapping_basis"] = (
                "Exact normalized station name"
            )

    elif region == "chennai":

        reporting_area = None

        if area in CONFLICTING_NAMES:

            item["mapping_status"] = (
                "conflicting_station_identity"
            )

        elif key_name in TAMBARAM:

            # Distinguish suburban OTTERI from
            # central Chennai P2 Otteri.

            if key_name != "otteri" or area == "OTTERI":

                reporting_area = "Tambaram"

        elif key_name in AVADI:

            reporting_area = "Avadi"

        elif key_name in CHENNAI:

            reporting_area = "Chennai"


        if reporting_area is not None:

            indicator = index.get((

                region,

                normalize(reporting_area),

                "district_or_city"

            ))

            if indicator is not None:

                item["mapping_status"] = (
                    "experimental_broader_context"
                )

                item["mapping_basis"] = (
                    "Explicit administrative "
                    "membership candidate"
                )


    if indicator is not None:

        item["reporting_area"] = (
            indicator["area_name"]
        )

        item["reporting_resolution"] = (
            indicator["spatial_resolution"]
        )

        item["experimental_indicator"] = {

            "score": indicator[
                "experimental_crime_score"
            ],

            "component_coverage_pct": indicator[
                "experimental_component_coverage_pct"
            ],

            "components": indicator["components"]

        }

    crosswalk.append(item)


assert len(crosswalk) == 182

assert len({

    (
        row["dataset_id"],
        row["record_number"]
    )

    for row in crosswalk

}) == 182

assert not any(
    row["scoring_eligible"]
    for row in crosswalk
)

assert sum(

    row["region"] == "cuttack"

    and row["experimental_indicator"] is not None

    for row in crosswalk

) == 18


# Verify important pilot-area mappings.

expected = {

    "MARAIMALAI_NAGAR": "Tambaram",
    "GUDUVANCHERI": "Tambaram",
    "F3 Nungambakkam PS": "Chennai",
    "F2 Egmore PS": "Chennai",
    "T6 Avadi PS": "Avadi"

}

for area, target in expected.items():

    matches = [

        row for row in crosswalk

        if row["region"] == "chennai"

        and row["jurisdiction_name"] == area

    ]

    assert len(matches) == 1

    assert matches[0]["reporting_area"] == target


output = {

    "reference_year": 2023,

    "boundary_sha256":
        fingerprint(BOUNDARIES),

    "indicator_sha256":
        fingerprint(INDICATORS),

    "production_scoring_enabled": False,

    "administrative_references": [

        "https://www.legitquest.com/act/chennai-city-police-extension-to-the-cities-of-avadi-and-tambaram-act-2022/B6C1",

        "https://indianexpress.com/article/cities/chennai/tamil-nadu-instructions-trifurcation-greater-chennai-commissionerate-7565536/"

    ],

    "crosswalk": crosswalk

}

OUTPUT.write_text(

    json.dumps(
        output,
        indent=2,
        allow_nan=False
    ),

    encoding="utf-8"

)

print("=" * 60)
print("CRIME GEOGRAPHICAL CROSSWALK")
print("=" * 60)

for region in ("chennai", "cuttack"):

    items = [

        row for row in crosswalk

        if row["region"] == region

    ]

    print("\nREGION:", region.upper())

    print("Total polygons:", len(items))

    print("Mapping statuses:", dict(Counter(

        row["mapping_status"]
        for row in items

    )))

    print("Mapped reporting areas:", dict(Counter(

        row["reporting_area"]

        for row in items

        if row["reporting_area"] is not None

    )))

    print("\nUNMAPPED OR CONFLICTING")

    for row in items:

        if row["experimental_indicator"] is None:

            print(

                row["jurisdiction_name"],

                "|", row["mapping_status"]

            )


print("\nPILOT AREA VERIFICATION")

for area, target in expected.items():

    print(area, "->", target)

print("\nOUTPUT:", OUTPUT)

print("PRODUCTION SCORING ELIGIBLE: 0")

print("\nALL CROSSWALK TESTS PASSED")
