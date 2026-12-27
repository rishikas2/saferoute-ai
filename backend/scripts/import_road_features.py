import argparse
import hashlib
import json

from pathlib import Path
from sqlalchemy import text

from app.core.database import get_engine


DATA_DIR = Path(r"D:\SafeRouteAI\data")

BATCH_SIZE = 500

REGIONS = {
    "chennai": [12.70, 79.90, 13.25, 80.35],
    "cuttack": [20.35, 85.70, 20.60, 86.10]
}


IMPORT_BATCH = text("""
WITH parsed AS MATERIALIZED (

    SELECT
        record,
        record->>'osm_id' AS osm_id,
        record->>'category' AS category,
        record->>'name' AS name,
        record->'tags' AS tags,

        ST_SetSRID(
            ST_GeomFromGeoJSON(record->'geometry'),
            4326
        ) AS geom

    FROM jsonb_array_elements(
        CAST(:records AS jsonb)
    ) AS items(record)

),

classified AS MATERIALIZED (

    SELECT *,

        CASE

            WHEN geom IS NULL
                THEN 'Missing geometry'

            WHEN ST_IsEmpty(geom)
                THEN 'Empty geometry'

            WHEN NOT ST_IsValid(geom)
                THEN 'Invalid geometry'

            WHEN category IS NULL
                OR category NOT IN (
                    'road',
                    'crossing',
                    'street_lamp'
                )
                THEN 'Unsupported category'

            WHEN category = 'road'
                AND ST_GeometryType(geom) != 'ST_LineString'
                THEN 'Expected road LineString'

            WHEN category = 'road'
                AND ST_Length(geom) <= 0
                THEN 'Zero length road'

            WHEN category IN ('crossing', 'street_lamp')
                AND ST_GeometryType(geom) != 'ST_Point'
                THEN 'Expected Point geometry'

            WHEN tags IS NULL
                OR jsonb_typeof(tags) != 'object'
                THEN 'Invalid tags'

            ELSE NULL

        END AS reason

    FROM parsed

),

accepted AS (

    INSERT INTO saferoute.road_features (
        region,
        osm_id,
        category,
        name,
        tags,
        geog
    )

    SELECT
        :region,
        osm_id,
        category,
        name,
        tags,
        CAST(geom AS geography)

    FROM classified

    WHERE reason IS NULL

    RETURNING osm_id

),

rejected AS (

    INSERT INTO saferoute.road_feature_rejections (
        region,
        osm_id,
        reason,
        record
    )

    SELECT
        :region,
        osm_id,
        reason,
        record

    FROM classified

    WHERE reason IS NOT NULL

    RETURNING osm_id

)

SELECT
    (SELECT COUNT(*) FROM accepted) AS accepted,
    (SELECT COUNT(*) FROM rejected) AS rejected
""")


def file_hash(path):

    digest = hashlib.sha256()

    with path.open("rb") as file:

        for chunk in iter(
            lambda: file.read(1024 * 1024), b""
        ):
            digest.update(chunk)

    return digest.hexdigest()


def import_batch(connection, region, batch):

    result = connection.execute(
        IMPORT_BATCH,
        {
            "region": region,
            "records": json.dumps(
                batch,
                ensure_ascii=False
            )
        }
    ).mappings().one()

    accepted = result["accepted"]
    rejected = result["rejected"]

    if accepted + rejected != len(batch):
        raise RuntimeError("Batch record count mismatch")

    return accepted, rejected


def import_region(region):

    raw = DATA_DIR / "raw" / f"{region}.osm.pbf"

    processed = (
        DATA_DIR / "processed"
        / f"{region}_roads.jsonl"
    )

    if not raw.exists() or not processed.exists():

        raise FileNotFoundError(
            "Required dataset files are missing"
        )

    print(f"\n===== IMPORTING {region.upper()} ROADS =====")

    raw_hash = file_hash(raw)
    processed_hash = file_hash(processed)

    accepted_total = 0
    rejected_total = 0
    input_total = 0

    with get_engine().begin() as connection:

        connection.execute(
            text("""
                DELETE FROM saferoute.road_datasets
                WHERE region = :region
            """),
            {"region": region}
        )

        connection.execute(
            text("""
                INSERT INTO saferoute.road_datasets (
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

                if not line.strip():
                    continue

                batch.append(json.loads(line))

                input_total += 1

                if len(batch) >= BATCH_SIZE:

                    accepted, rejected = import_batch(
                        connection,
                        region,
                        batch
                    )

                    accepted_total += accepted
                    rejected_total += rejected

                    batch.clear()

                    if input_total % 10000 == 0:

                        print(
                            "Processed:", input_total,
                            "| Accepted:", accepted_total,
                            "| Rejected:", rejected_total
                        )

        if batch:

            accepted, rejected = import_batch(
                connection,
                region,
                batch
            )

            accepted_total += accepted
            rejected_total += rejected

        if accepted_total == 0:
            raise RuntimeError("No valid road records")

        if input_total != accepted_total + rejected_total:
            raise RuntimeError("Final record count mismatch")

    print("\nInput records:", input_total)
    print("Accepted:", accepted_total)
    print("Rejected:", rejected_total)

    print("ROAD IMPORT SUCCESSFUL")


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "region",
        choices=REGIONS
    )

    args = parser.parse_args()

    import_region(args.region)
