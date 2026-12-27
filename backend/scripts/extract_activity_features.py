import argparse
import json
import osmium

from pathlib import Path
from collections import Counter

from app.services.facility_classifier import classify_facility


DATA_DIR = Path(r"D:\SafeRouteAI\data")

GEOMETRY_FACTORY = osmium.geom.GeoJSONFactory()


class ActivityExtractor(osmium.SimpleHandler):

    def __init__(self, output):

        super().__init__()

        self.output = output
        self.counts = Counter()
        self.seen = set()
        self.candidates = set()


    def classify(self, tags):

        result = classify_facility(tags)

        if result["category"]:
            return result

        amenity = tags.get("amenity", "")
        shop = tags.get("shop", "")

        if amenity in {
            "restaurant", "cafe", "fast_food"
        }:

            category = "food_establishment"

        elif shop and shop not in {
            "vacant", "closed", "no"
        }:

            category = "shop"

        else:
            return None

        flags = []

        if tags.get("access") in {"private", "no"}:
            flags.append("restricted_access")

        return {
            "category": category,
            "classification_status": (
                "needs_review" if flags else "mapped"
            ),
            "classification_flags": flags
        }


    def write_feature(
        self, osm_id, tags, classification, geometry
    ):

        if osm_id in self.seen:
            return

        feature = {
            "osm_id": osm_id,
            "name": (
                tags.get("name:en")
                or tags.get("name")
            ),
            "category": classification["category"],
            "classification_status": (
                classification["classification_status"]
            ),
            "classification_flags": (
                classification["classification_flags"]
            ),
            "geometry": geometry,
            "tags": tags,
            "source": "OpenStreetMap"
        }

        self.output.write(
            json.dumps(feature, ensure_ascii=False) + "\n"
        )

        self.seen.add(osm_id)

        self.counts[feature["category"]] += 1

        self.counts[
            feature["classification_status"]
        ] += 1


    def node(self, obj):

        tags = dict(obj.tags)

        classification = self.classify(tags)

        if not classification:
            return

        osm_id = f"node/{obj.id}"

        self.candidates.add(osm_id)

        if not obj.location.valid():

            self.counts["invalid_geometry"] += 1

            return

        geometry = {
            "type": "Point",
            "coordinates": [
                obj.location.lon,
                obj.location.lat
            ]
        }

        self.write_feature(
            osm_id, tags, classification, geometry
        )


    def way(self, obj):

        if self.classify(dict(obj.tags)):

            self.candidates.add(f"way/{obj.id}")


    def relation(self, obj):

        if self.classify(dict(obj.tags)):

            self.candidates.add(f"relation/{obj.id}")


    def area(self, obj):

        tags = dict(obj.tags)

        classification = self.classify(tags)

        if not classification:
            return

        osm_type = (
            "way" if obj.from_way() else "relation"
        )

        osm_id = f"{osm_type}/{obj.orig_id()}"

        self.candidates.add(osm_id)

        try:

            geometry = json.loads(
                GEOMETRY_FACTORY.create_multipolygon(obj)
            )

        except (RuntimeError, ValueError):

            self.counts["invalid_geometry"] += 1

            return

        self.write_feature(
            osm_id, tags, classification, geometry
        )


def extract(region):

    source = DATA_DIR / "raw" / f"{region}.osm.pbf"

    destination = (
        DATA_DIR / "processed"
        / f"{region}_activity.jsonl"
    )

    partial = destination.with_suffix(".jsonl.part")

    if not source.exists():
        raise FileNotFoundError(source)

    print(f"\n===== EXTRACTING {region.upper()} =====")

    with partial.open("w", encoding="utf-8") as output:

        extractor = ActivityExtractor(output)

        extractor.apply_file(
            str(source),
            locations=True,
            idx="flex_mem"
        )

    partial.replace(destination)

    for key, value in sorted(extractor.counts.items()):

        print(key, ":", value)

    print("Total extracted:", len(extractor.seen))

    print(
        "Candidates without extracted geometry:",
        len(extractor.candidates - extractor.seen)
    )

    print("Saved:", destination)

    print("EXTRACTION COMPLETE")


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument("region")

    args = parser.parse_args()

    extract(args.region)
