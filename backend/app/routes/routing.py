import httpx

from fastapi import APIRouter, HTTPException, Query

from app.services.routing_service import generate_walking_routes
from app.services.route_activity_integration import attach_route_activity
from app.services.route_safety_integration import attach_route_safety

router = APIRouter(
    prefix="/api/routes",
    tags=["Routing"]
)


@router.get("/walking")
async def walking_routes(
    start_lat: float = Query(..., ge=-90, le=90),
    start_lon: float = Query(..., ge=-180, le=180),
    end_lat: float = Query(..., ge=-90, le=90),
    end_lon: float = Query(..., ge=-180, le=180)
):
    if start_lat == end_lat and start_lon == end_lon:
        raise HTTPException(
            status_code=400,
            detail="Starting location and destination must be different."
        )

    try:
        routes = await generate_walking_routes(
            start_lat,
            start_lon,
            end_lat,
            end_lon
        )

        if not routes:
            raise HTTPException(
                status_code=404,
                detail="No walking routes found."
            )

        routes = await attach_route_activity(routes)

        routes, comparison = await attach_route_safety(routes)

        return {
            "profile": "foot-walking",
            "count": len(routes),
            "routes": routes,
            "safety_comparison": comparison,
            "attribution": "OpenRouteService and OpenStreetMap contributors"
        }

    except RuntimeError:
        raise HTTPException(
            status_code=503,
            detail="Routing service is not configured."
        )

    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="Routing service timed out."
        )

    except httpx.HTTPStatusError as exc:
        if exc.response.status_code in (401, 403):
            raise HTTPException(
                status_code=502,
                detail="Routing provider authentication failed."
            )

        if exc.response.status_code == 429:
            raise HTTPException(
                status_code=429,
                detail="Routing API request limit reached."
            )

        if exc.response.status_code == 404:
            raise HTTPException(
                status_code=404,
                detail="No walking route could be calculated."
            )

        raise HTTPException(
            status_code=502,
            detail="Routing provider could not calculate the route."
        )

    except httpx.RequestError:
        raise HTTPException(
            status_code=502,
            detail="Unable to connect to the routing provider."
        )
