import httpx

from app.services.facility_service import (
    discover_facilities
)

from app.services.ors_extended_service import (
    MAX_BATCH_SIZE,
    get_walking_matrix,
    ORSResponseError
)


MAX_RANKING_CANDIDATES = 100


async def get_nearby_facilities(
    lat,
    lon,
    category=None,
    rank=False
):

    result = await discover_facilities(lat, lon)

    facilities = [
        {
            **facility,
            "distance_m": None,
            "duration_seconds": None,
            "reachable": None,
            "rank": None
        }
        for facility in result["facilities"]
        if (
            category is None
            or facility["category"] == category
        )
    ]

    result = {
        **result,
        "facilities": facilities,
        "count": len(facilities),
        "ranking_status": "not_requested",
        "ranking_method": None
    }


    if not rank:
        return result


    if not facilities:

        result["ranking_status"] = "no_candidates"

        return result


    if len(facilities) > MAX_RANKING_CANDIDATES:

        result["ranking_status"] = "candidate_limit"

        return result


    origin = [lon, lat]

    ranked_facilities = []

    try:

        for offset in range(
            0,
            len(facilities),
            MAX_BATCH_SIZE
        ):

            batch = facilities[
                offset:offset + MAX_BATCH_SIZE
            ]

            destinations = [
                [
                    facility["longitude"],
                    facility["latitude"]
                ]
                for facility in batch
            ]

            matrix = await get_walking_matrix(
                origin,
                destinations
            )

            for item in matrix:

                facility = batch[item["index"]]

                ranked_facilities.append({
                    **facility,
                    "distance_m": item["distance_m"],
                    "duration_seconds": (
                        item["duration_seconds"]
                    ),
                    "reachable": item["reachable"]
                })


    except (
        httpx.HTTPError,
        ORSResponseError,
        RuntimeError
    ):

        # Retain facility discovery results when ranking fails.

        result["ranking_status"] = "unavailable"

        return result


    reachable = [
        item
        for item in ranked_facilities
        if item["reachable"]
    ]

    unreachable = [
        item
        for item in ranked_facilities
        if not item["reachable"]
    ]


    reachable.sort(
        key=lambda item: (
            item["duration_seconds"],
            item["distance_m"],
            item["id"]
        )
    )


    for index, facility in enumerate(
        reachable,
        start=1
    ):

        facility["rank"] = index


    result["facilities"] = (
        reachable + unreachable
    )

    result["ranking_status"] = "complete"

    result["ranking_method"] = (
        "pedestrian_network_duration"
    )

    return result
