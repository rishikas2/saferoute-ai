import re


FACILITY_CATEGORIES = {
    "hospital",
    "police",
    "pharmacy"
}

KNOWN_CATEGORIES = FACILITY_CATEGORIES | {
    "clinic",
    "doctor",
    "dentist",
    "veterinary"
}


def normalize(value):

    if not isinstance(value, str):
        return ""

    value = value.strip().lower()

    if value == "doctors":
        return "doctor"

    return value


def classify_facility(tags):

    if not isinstance(tags, dict):
        tags = {}

    amenity = normalize(tags.get("amenity"))
    healthcare = normalize(tags.get("healthcare"))

    name = " ".join([
        normalize(tags.get("name")),
        normalize(tags.get("name:en"))
    ])

    candidates = [
        category
        for category in (amenity, healthcare)
        if category in FACILITY_CATEGORIES
    ]

    category = candidates[0] if candidates else None

    flags = []

    if category is None:

        return {
            "category": None,
            "classification_status": "unsupported",
            "classification_flags": []
        }

    if (
        amenity in KNOWN_CATEGORIES
        and healthcare in KNOWN_CATEGORIES
        and amenity != healthcare
    ):

        flags.append("conflicting_category_tags")

    if category != "police" and re.search(
        r"\b(police station|commissioner of police|police office)\b",
        name
    ):

        flags.append("potential_police_name_conflict")

    if category == "hospital" and re.search(
        r"\bclinic\b", name
    ) and not re.search(r"\bhospital\b", name):

        flags.append("potential_clinic_name_conflict")

    if normalize(tags.get("access")) in {"private", "no"}:

        flags.append("restricted_access")

    return {
        "category": category,
        "classification_status": (
            "needs_review" if flags else "mapped"
        ),
        "classification_flags": flags
    }
