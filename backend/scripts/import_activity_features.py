import argparse
import hashlib
import json

from pathlib import Path
from collections import Counter
from sqlalchemy import text

from app.core.database import get_engine


DATA_DIR = Path(r"D:\SafeRouteAI\data")
BATCH_SIZE = 500

REGIONS = {
    "chennai": [12.70, 79.90, 13.25, 80.35],
    "cuttack": [20.35, 85.70, 20.60, 86.10]
}


INSERT_FEATURES = text("""
WITH parsed AS MATERIALIZED (
    SELECT
        f.*,
        ST_SetSRID(
            ST_GeomFromGeoJSON(f.geometry), 4326
        ) AS geom

    FROM jsonb_to_recordset(
        CAST(:records AS jsonb)
    ) AS f(
        osm_id text,
        name text,
        category text,
        classification_status text,
        classification_flags jsonb,
        tags jsonb,
        geometry jsonb
    )
)

INSERT INTO saferoute.activity_features (
    region,
    osm_id,
    name,
    category,
    classification_status,
    classification_flags,
    tags,
    geog
)

SELECT
    :region,
    osm_id,
    name,
    category,
    classification_status,
    classification_flags,
    tags,
    CAST(geom AS geography)

FROM parsed

WHERE ST_IsValid(geom)
AND NOT ST_IsEmpty(geom)
AND ST_GeometryType(geom) IN (
    'ST_Point',
    'ST_MultiPolygon'
)

RETURNING osm_id
""")


def file_hash(path):

    digest = hashlib.sha256()

    with path.open("rb") as file:

        for chunk in iter(
            lambda: file.read(1024 * 1024), b""
        ):
            digest.update(chunk)

    return digest.hexdigest()


def insert_batch(connection, region, batch):

    inserted = connection.execute(
        INSERT_FEATURES,
        {
            "region": region,
            "records": json.dumps(
                batch, ensure_ascii=False
            )
        }
    ).scalars().all()

    if len(inserted) != len(batch):

        missing = {
            item["osm_id"] for item in batch
        } - set(inserted)

        raise RuntimeError(
            f"Invalid or rejected geometries: {missing}"
        )

    return len(inserted)


def import_region(region):

    raw = DATA_DIR / "raw" / f"{region}.osm.pbf"

    processed = (
        DATA_DIR / "processed"
        / f"{region}_activity.jsonl"
    )

    if not raw.exists() or not processed.exists():

        raise FileNotFoundError(
            "Required dataset files are missing"
        )

    raw_hash = file_hash(raw)
    processed_hash = file_hash(processed)

    total = 0
    counts = Counter()

    print(f"\n===== IMPORTING {region.upper()} =====")

    with get_engine().begin() as connection:

        connection.execute(
            text("""
                DELETE FROM saferoute.activity_datasets
                WHERE region = :region
            """),
            {"region": region}
        )

        connection.execute(
            text("""
                INSERT INTO saferoute.activity_datasets (
                    region,
                    bounds,
                    source_sha256,
                    processed_sha256
                )

                VALUES (
                    :region,
                    CAST(:bounds AS jsonb),
                    :source_hash,
                    :processed_hash
                )
            """),
            {
                "region": region,
                "bounds": json.dumps(REGIONS[region]),
                "source_hash": raw_hash,
                "processed_hash": processed_hash
            }
        )

        batch = []

        with processed.open(
            "r", encoding="utf-8"
        ) as file:

            for line in file:

                feature = json.loads(line)

                counts[feature["category"]] += 1

                batch.append(feature)

                if len(batch) >= BATCH_SIZE:

                    total += insert_batch(
                        connection, region, batch
                    )

                    print("Imported:", total)

                    batch.clear()

        if batch:

            total += insert_batch(
                connection, region, batch
            )

        if total == 0:

            raise RuntimeError("Empty dataset")

    for category, count in sorted(counts.items()):

        print(category, ":", count)

    print("Total committed:", total)

    print("IMPORT SUCCESSFUL")


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "region",
        choices=REGIONS
    )

    args = parser.parse_args()

    import_region(args.region)
