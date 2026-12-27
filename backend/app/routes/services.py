from typing import Literal

import httpx

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.facility_ranking_service import (
    get_nearby_facilities
)

from app.services.overpass_service import (
    OverpassError,
    OverpassRateLimitError,
    OverpassUnavailableError
)


router = APIRouter(
    prefix="/api/services",
    tags=["Essential Services"]
)


class NearbyFacilitiesRequest(BaseModel):

    latitude: float = Field(
        ge=-90,
        le=90
    )

    longitude: float = Field(
        ge=-180,
        le=180
    )

    category: Literal[
        "hospital",
        "police",
        "pharmacy"
    ] | None = None

    rank: bool = False


@router.post("/nearby")
async def nearby_facilities(
    request: NearbyFacilitiesRequest
):

    try:

        return await get_nearby_facilities(
            lat=request.latitude,
            lon=request.longitude,
            category=request.category,
            rank=request.rank
        )


    except OverpassRateLimitError as exc:

        raise HTTPException(
            status_code=429,
            detail=(
                "Facility discovery is temporarily rate limited. "
                "Please try again later."
            )
        ) from exc


    except OverpassUnavailableError as exc:

        raise HTTPException(
            status_code=503,
            detail=(
                "Facility data is temporarily unavailable. "
                "Other navigation features remain available."
            )
        ) from exc


    except httpx.TimeoutException as exc:

        raise HTTPException(
            status_code=504,
            detail="Facility provider timed out."
        ) from exc


    except (httpx.HTTPError, OverpassError) as exc:

        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve geographical facility data."
        ) from exc
