import argparse
import json
import osmium

from pathlib import Path
from collections import Counter


DATA_DIR = Path(r"D:\SafeRouteAI\data")

FACTORY = osmium.geom.GeoJSONFactory()


class RoadExtractor(osmium.SimpleHandler):

    def __init__(self, output):

        super().__init__()

        self.output = output
        self.counts = Counter()


    def write_feature(self, osm_id, category, tags, geometry):

        record = {
            "osm_id": osm_id,
            "category": category,
            "name": tags.get("name:en") or tags.get("name"),
            "geometry": geometry,
            "tags": tags,
            "source": "OpenStreetMap"
        }

        self.output.write(
            json.dumps(record, ensure_ascii=False) + "\n"
        )

        self.counts[category] += 1


    def way(self, obj):

        tags = dict(obj.tags)

        highway = tags.get("highway")

        if not highway:
            return

        if tags.get("area") == "yes":

            self.counts["excluded_area_ways"] += 1

            return

        if highway in {"proposed", "abandoned", "razed"}:
            return

        if any(not node.location.valid() for node in obj.nodes):

            self.counts["missing_node_locations"] += 1

            return

        try:

            geometry = json.loads(
                FACTORY.create_linestring(obj)
            )

        except (RuntimeError, ValueError):

            self.counts["invalid_road_geometry"] += 1

            return

        self.write_feature(
            f"way/{obj.id}",
            "road",
            tags,
            geometry
        )

        lighting = tags.get("lit")

        if lighting == "yes":
            self.counts["lighting_yes"] += 1

        elif lighting == "no":
            self.counts["lighting_no"] += 1

        else:
            self.counts["lighting_unknown_or_other"] += 1

        if any(
            key == "sidewalk" or key.startswith("sidewalk:")
            for key in tags
        ):

            self.counts["sidewalk_information"] += 1

        else:

            self.counts["sidewalk_tags_missing"] += 1

        if highway == "footway":
            self.counts["footways"] += 1

        if tags.get("footway") == "sidewalk":
            self.counts["separately_mapped_sidewalks"] += 1

        if tags.get("footway") == "crossing":
            self.counts["crossing_ways"] += 1

        if tags.get("surface"):
            self.counts["surface_information"] += 1


    def node(self, obj):

        tags = dict(obj.tags)

        highway = tags.get("highway")

        if highway == "crossing":

            category = "crossing"

        elif highway == "street_lamp":

            category = "street_lamp"

        else:

            return

        if not obj.location.valid():

            self.counts["invalid_point_geometry"] += 1

            return

        geometry = {
            "type": "Point",
            "coordinates": [
                obj.location.lon,
                obj.location.lat
            ]
        }

        self.write_feature(
            f"node/{obj.id}",
            category,
            tags,
            geometry
        )


def extract(region):

    source = DATA_DIR / "raw" / f"{region}.osm.pbf"

    destination = (
        DATA_DIR / "processed"
        / f"{region}_roads.jsonl"
    )

    partial = destination.with_suffix(".jsonl.part")

    if not source.exists():
        raise FileNotFoundError(source)

    print(f"\n===== EXTRACTING {region.upper()} ROADS =====")

    with partial.open("w", encoding="utf-8") as output:

        extractor = RoadExtractor(output)

        extractor.apply_file(
            str(source),
            locations=True,
            idx="flex_mem"
        )

    if extractor.counts["road"] == 0:
        raise RuntimeError("No road geometries extracted")

    partial.replace(destination)

    for key, value in sorted(extractor.counts.items()):

        print(key, ":", value)

    print("\nSaved:", destination)

    print("ROAD EXTRACTION COMPLETE")


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "region",
        choices=["chennai", "cuttack"]
    )

    args = parser.parse_args()

    extract(args.region)
