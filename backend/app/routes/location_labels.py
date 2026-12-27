from fastapi import APIRouter, HTTPException, Query

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.database import get_engine


router = APIRouter(
    prefix="/api/geocode",
    tags=["Geocoding"]
)


LOCAL_LABEL = text("""
WITH target AS (

    SELECT ST_SetSRID(
        ST_MakePoint(:lon, :lat), 4326
    )::geography AS geog

),

candidates AS (

    SELECT
        f.name,
        ST_Distance(f.geog, t.geog) AS distance_m

    FROM saferoute.activity_features f
    CROSS JOIN target t

    WHERE f.classification_status = 'mapped'
    AND NULLIF(BTRIM(f.name), '') IS NOT NULL
    AND ST_DWithin(f.geog, t.geog, 100)

    UNION ALL

    SELECT
        r.name,
        ST_Distance(r.geog, t.geog) AS distance_m

    FROM saferoute.road_features r
    CROSS JOIN target t

    WHERE r.category = 'road'
    AND NULLIF(BTRIM(r.name), '') IS NOT NULL
    AND ST_DWithin(r.geog, t.geog, 60)

)

SELECT name, distance_m
FROM candidates
ORDER BY distance_m, name
LIMIT 1
""")


@router.get("/local-label")
def local_label(
    lat: float = Query(ge=-90, le=90),
    lon: float = Query(ge=-180, le=180)
):

    try:

        with get_engine().connect() as connection:

            row = connection.execute(
                LOCAL_LABEL,
                {"lat": lat, "lon": lon}
            ).mappings().first()

    except SQLAlchemyError:

        raise HTTPException(
            status_code=503,
            detail="Local name lookup unavailable"
        )

    if row is None:

        return {
            "name": None,
            "distance_m": None,
            "approximate": True
        }

    return {
        "name": row["name"],
        "distance_m": round(row["distance_m"], 2),
        "approximate": True,
        "source": "OpenStreetMap contributors"
    }
