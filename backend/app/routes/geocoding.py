import httpx

from fastapi import APIRouter, HTTPException, Query

from app.services.geocoding_service import search_destination

router = APIRouter(
    prefix="/api/geocode",
    tags=["Geocoding"]
)


@router.get("/search")
async def geocode_search(
    q: str = Query(..., min_length=3, max_length=150)
):
    query = q.strip()

    if len(query) < 3:
        raise HTTPException(
            status_code=422,
            detail="Enter at least three characters."
        )

    try:
        results = await search_destination(query)

        return {
            "query": query,
            "count": len(results),
            "results": results,
            "attribution": "OpenStreetMap contributors"
        }

    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="Destination search timed out. Please try again."
        )

    except httpx.HTTPError:
        raise HTTPException(
            status_code=502,
            detail="Geocoding service is temporarily unavailable."
        )
