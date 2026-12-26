from app.services.ors_service import generate_ors_walking_routes


async def generate_walking_routes(
    start_latitude: float,
    start_longitude: float,
    end_latitude: float,
    end_longitude: float
) -> list[dict]:

    return await generate_ors_walking_routes(
        start_latitude=start_latitude,
        start_longitude=start_longitude,
        end_latitude=end_latitude,
        end_longitude=end_longitude
    )
