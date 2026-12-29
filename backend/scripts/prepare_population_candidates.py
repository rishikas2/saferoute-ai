import json
import hashlib

from pathlib import Path
from collections import Counter

import numpy as np
import rasterio

from rasterio.mask import mask
from rasterio.features import geometry_mask
from rasterio.warp import transform_geom


ROOT = Path(r"D:\SafeRouteAI\data")

RASTER = (
    ROOT / "raw" / "population"
    / "ind_pop_2023_CN_100m_R2025A_v1.tif"
)

OUTPUT = ROOT / "processed" / "population"

BOUNDARIES = OUTPUT / "jurisdictions.geojson"

YEAR = 2023


def sha256(path):

    with path.open("rb") as file:

        return hashlib.file_digest(
            file, "sha256"
        ).hexdigest()


features = json.loads(

    BOUNDARIES.read_text(
        encoding="utf-8-sig"
    )

)["features"]


results = []


with rasterio.open(RASTER) as ds:

    assert ds.count == 1
    assert ds.crs is not None

    print("Raster CRS:", ds.crs)
    print("Resolution:", ds.res)
    print("Raster dimensions:", ds.width, ds.height)
    print("NoData:", ds.nodata)
    print("Jurisdictions:", len(features))

    for number, feature in enumerate(features, 1):

        props = feature["properties"]

        geom = transform_geom(

            "EPSG:4326",

            ds.crs,

            feature["geometry"]

        )

        result = {

            "dataset_id": props["dataset_id"],
            "record_number": props["record_number"],
            "region": props["region"],
            "area_name": props["area_name"],
            "population_year": YEAR,
            "population_estimate": None,
            "historical_boundary_verified":
                props["historical_boundary_verified"],

            "scoring_eligible": False

        }

        try:

            data, transform = mask(

                ds,

                [geom],

                crop=True,

                filled=False,

                all_touched=False,

                indexes=1

            )

            inside = geometry_mask(

                [geom],

                out_shape=data.shape,

                transform=transform,

                invert=True,

                all_touched=False

            )

            values = np.asarray(data.data)

            valid = (

                inside

                & ~np.ma.getmaskarray(data)

                & np.isfinite(values)

                & (values >= 0)

            )

            selected_cells = int(
                np.count_nonzero(inside)
            )

            valid_cells = int(
                np.count_nonzero(valid)
            )

            result["selected_cells"] = selected_cells
            result["valid_cells"] = valid_cells

            result["nodata_cells"] = (
                selected_cells - valid_cells
            )

            if valid_cells > 0:

                population = float(

                    values[valid].sum(
                        dtype=np.float64
                    )

                )

                result["population_estimate"] = round(
                    population, 2
                )

                result["status"] = "estimated"

            else:

                result["status"] = "no_valid_cells"

        except ValueError:

            result["status"] = "no_raster_overlap"

        results.append(result)

        print(

            f"[{number}/{len(features)}]",

            result["region"],

            result["area_name"],

            "| Population:",

            result["population_estimate"],

            "|", result["status"],

            flush=True

        )


document = {

    "source": "WorldPop R2025A v1",

    "reference_year": YEAR,

    "raster_filename": RASTER.name,

    "raster_sha256": sha256(RASTER),

    "boundary_file_sha256": sha256(BOUNDARIES),

    "method": "Sum valid population cells by pixel centre",

    "population_is_estimated": True,

    "historical_compatibility_required": True,

    "results": results

}


destination = OUTPUT / "jurisdiction_population_2023.json"

destination.write_text(

    json.dumps(
        document,
        indent=2,
        allow_nan=False
    ),

    encoding="utf-8"

)


print("\nPOPULATION EXTRACTION SUMMARY")

for region in sorted({
    item["region"] for item in results
}):

    items = [
        item for item in results
        if item["region"] == region
    ]

    statuses = Counter(
        item["status"] for item in items
    )

    print(region, dict(statuses))


print("\nOutput:", destination)

assert len(results) == len(features)

print("JURISDICTION POPULATION EXTRACTION COMPLETE")
