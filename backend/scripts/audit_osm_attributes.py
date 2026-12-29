import json
from pathlib import Path
from collections import Counter

try:
    import osmium
except ImportError:
    raise SystemExit(
        "Pyosmium unavailable in this Python environment. "
        "Use the existing environment used for OSM extraction. "
        "Do not reinstall anything."
    )

ROOT = Path(r"D:\SafeRouteAI\data\raw")

FILES = {
    "chennai": ROOT / "chennai.osm.pbf",
    "cuttack": ROOT / "cuttack.osm.pbf"
}

KEYS = {

    "lit",
    "sidewalk",
    "sidewalk:both",
    "sidewalk:left",
    "sidewalk:right",
    "foot",
    "foot:conditional",
    "access",
    "access:conditional",
    "maxspeed",
    "maxspeed:conditional",
    "surface",
    "smoothness",
    "crossing",
    "crossing:signals",
    "crossing:markings",
    "highway",
    "footway",
    "service",
    "lanes"

}


class AttributeAudit(osmium.SimpleHandler):

    def __init__(self):

        super().__init__()

        self.counts = Counter()
        self.road_tags = Counter()
        self.highway_types = Counter()
        self.lighting_values = Counter()
        self.sidewalk_values = Counter()
        self.crossing_values = Counter()

    def node(self, node):

        tags = node.tags

        if tags.get("highway") == "street_lamp":

            self.counts["streetlamp_nodes"] += 1

        if tags.get("highway") == "crossing":

            self.counts["crossing_nodes"] += 1

            self.crossing_values[
                tags.get("crossing", "unknown")
            ] += 1

        if tags.get("amenity") == "street_lamp":

            self.counts[
                "amenity_streetlamp_nodes"
            ] += 1

    def way(self, way):

        tags = way.tags

        highway = tags.get("highway")

        if not highway:
            return

        self.counts["highway_ways"] += 1

        self.highway_types[highway] += 1

        for key in KEYS:

            if tags.get(key) is not None:

                self.road_tags[key] += 1

        self.lighting_values[
            tags.get("lit", "missing")
        ] += 1

        self.sidewalk_values[
            tags.get("sidewalk", "missing")
        ] += 1

        if any(

            tags.get(key) is not None

            for key in (

                "sidewalk",
                "sidewalk:both",
                "sidewalk:left",
                "sidewalk:right"

            )

        ):

            self.counts[
                "ways_with_any_sidewalk_tag"
            ] += 1

        if tags.get("footway") == "crossing":

            self.counts["crossing_ways"] += 1


results = {}

for region, path in FILES.items():

    assert path.exists(), f"Missing file: {path}"

    audit = AttributeAudit()

    audit.apply_file(
        str(path),
        locations=False
    )

    result = {

        "source": str(path),

        "counts": dict(audit.counts),

        "road_tags": dict(audit.road_tags),

        "highway_types": dict(
            audit.highway_types
        ),

        "lighting_values": dict(
            audit.lighting_values
        ),

        "sidewalk_values": dict(
            audit.sidewalk_values
        ),

        "crossing_values": dict(
            audit.crossing_values
        )

    }

    results[region] = result

    print("\n" + "=" * 60)
    print("RAW OSM AUDIT:", region.upper())
    print("=" * 60)

    print(json.dumps(result, indent=2))


output = Path(
    r"D:\SafeRouteAI\data\processed\osm_attribute_audit.json"
)

output.parent.mkdir(
    parents=True,
    exist_ok=True
)

output.write_text(

    json.dumps(results, indent=2),

    encoding="utf-8"

)

print("\nOutput:", output)

print("RAW OSM ATTRIBUTE AUDIT COMPLETE")
