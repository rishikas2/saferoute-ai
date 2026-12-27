import unittest
import time

from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx

from fastapi.testclient import TestClient

from main import app

from app.services.overpass_service import (
    OverpassService,
    OverpassRateLimitError,
    OverpassUnavailableError
)

from app.services.facility_ranking_service import (
    get_nearby_facilities
)


OVERPASS_MODULE = "app.services.overpass_service"

RANKING_MODULE = "app.services.facility_ranking_service"

ROUTE_MODULE = "app.routes.services"


PRIMARY = "https://primary.example/api/interpreter"

SECONDARY = "https://secondary.example/api/interpreter"


FACILITIES = {
    "count": 2,
    "facilities": [
        {
            "id": "node/1",
            "name": "Test Hospital A",
            "category": "hospital",
            "latitude": 22.56,
            "longitude": 88.36
        },
        {
            "id": "node/2",
            "name": "Test Hospital B",
            "category": "hospital",
            "latitude": 22.57,
            "longitude": 88.37
        }
    ],
    "attribution": "OpenStreetMap contributors"
}


MATRIX = [
    {
        "index": 0,
        "distance_m": 1000,
        "duration_seconds": 800,
        "reachable": True
    },
    {
        "index": 1,
        "distance_m": 1200,
        "duration_seconds": 700,
        "reachable": True
    }
]


def provider_error(status):

    request = httpx.Request("POST", PRIMARY)

    response = httpx.Response(
        status,
        request=request
    )

    return httpx.HTTPStatusError(
        "Test provider failure",
        request=request,
        response=response
    )


class TestOverpassReliability(
    unittest.IsolatedAsyncioTestCase
):

    async def test_fallback_after_504(self):

        service = OverpassService()

        settings = SimpleNamespace(
            overpass_url=PRIMARY,
            overpass_fallback_url=SECONDARY
        )

        with (
            patch(
                f"{OVERPASS_MODULE}.get_settings",
                return_value=settings
            ),
            patch.object(
                service,
                "_fetch",
                new=AsyncMock(side_effect=[
                    provider_error(504),
                    {"elements": []}
                ])
            ) as fetch,
            patch(
                f"{OVERPASS_MODULE}.REQUEST_INTERVAL_SECONDS",
                0
            )
        ):

            result = await service.query("test query")

        self.assertEqual(result, {"elements": []})

        self.assertEqual(fetch.await_count, 2)

        self.assertGreater(
            service.provider_cooldowns[PRIMARY],
            time.monotonic()
        )


    async def test_open_circuit_blocks_provider(self):

        service = OverpassService()

        service.provider_cooldowns[PRIMARY] = (
            time.monotonic() + 120
        )

        with (
            patch.object(
                service,
                "get_providers",
                return_value=[PRIMARY]
            ),
            patch.object(
                service,
                "_fetch",
                new=AsyncMock()
            ) as fetch
        ):

            with self.assertRaises(
                OverpassUnavailableError
            ):

                await service.query("test query")

        fetch.assert_not_awaited()


    async def test_no_fallback_after_rate_limit(self):

        service = OverpassService()

        with (
            patch.object(
                service,
                "get_providers",
                return_value=[PRIMARY, SECONDARY]
            ),
            patch.object(
                service,
                "_fetch",
                new=AsyncMock(
                    side_effect=OverpassRateLimitError(
                        "Rate limited"
                    )
                )
            ) as fetch
        ):

            with self.assertRaises(
                OverpassRateLimitError
            ):

                await service.query("test query")

        fetch.assert_awaited_once()


    async def test_no_fallback_after_bad_request(self):

        service = OverpassService()

        with (
            patch.object(
                service,
                "get_providers",
                return_value=[PRIMARY, SECONDARY]
            ),
            patch.object(
                service,
                "_fetch",
                new=AsyncMock(
                    side_effect=provider_error(400)
                )
            ) as fetch
        ):

            with self.assertRaises(httpx.HTTPStatusError):

                await service.query("test query")

        fetch.assert_awaited_once()


class TestFacilityRanking(
    unittest.IsolatedAsyncioTestCase
):

    async def test_rank_by_walking_time(self):

        with (
            patch(
                f"{RANKING_MODULE}.discover_facilities",
                new=AsyncMock(return_value=FACILITIES)
            ),
            patch(
                f"{RANKING_MODULE}.get_walking_matrix",
                new=AsyncMock(return_value=MATRIX)
            )
        ):

            result = await get_nearby_facilities(
                22.55,
                88.35,
                rank=True
            )

        self.assertEqual(
            result["facilities"][0]["id"],
            "node/2"
        )

        self.assertEqual(
            result["facilities"][0]["rank"],
            1
        )

        self.assertEqual(
            result["ranking_status"],
            "complete"
        )


    async def test_no_matrix_when_not_requested(self):

        with (
            patch(
                f"{RANKING_MODULE}.discover_facilities",
                new=AsyncMock(return_value=FACILITIES)
            ),
            patch(
                f"{RANKING_MODULE}.get_walking_matrix",
                new=AsyncMock()
            ) as matrix
        ):

            result = await get_nearby_facilities(
                22.55,
                88.35
            )

        matrix.assert_not_awaited()

        self.assertEqual(
            result["ranking_status"],
            "not_requested"
        )


    async def test_matrix_failure_preserves_facilities(self):

        with (
            patch(
                f"{RANKING_MODULE}.discover_facilities",
                new=AsyncMock(return_value=FACILITIES)
            ),
            patch(
                f"{RANKING_MODULE}.get_walking_matrix",
                new=AsyncMock(
                    side_effect=RuntimeError(
                        "Routing provider unavailable"
                    )
                )
            )
        ):

            result = await get_nearby_facilities(
                22.55,
                88.35,
                rank=True
            )

        self.assertEqual(result["count"], 2)

        self.assertEqual(
            result["ranking_status"],
            "unavailable"
        )

        self.assertIsNone(
            result["facilities"][0]["duration_seconds"]
        )


    async def test_category_filter(self):

        with patch(
            f"{RANKING_MODULE}.discover_facilities",
            new=AsyncMock(return_value=FACILITIES)
        ):

            result = await get_nearby_facilities(
                22.55,
                88.35,
                category="police"
            )

        self.assertEqual(result["count"], 0)


class TestFacilityEndpoint(unittest.TestCase):

    def setUp(self):

        self.client = TestClient(app)


    def test_nearby_endpoint(self):

        with patch(
            f"{ROUTE_MODULE}.get_nearby_facilities",
            new=AsyncMock(return_value=FACILITIES)
        ):

            response = self.client.post(
                "/api/services/nearby",
                json={
                    "latitude": 19.076,
                    "longitude": 72.8777,
                    "rank": False
                }
            )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(response.json()["count"], 2)


    def test_invalid_coordinates(self):

        response = self.client.post(
            "/api/services/nearby",
            json={
                "latitude": 100,
                "longitude": 88.35
            }
        )

        self.assertEqual(response.status_code, 422)


    def test_invalid_category(self):

        response = self.client.post(
            "/api/services/nearby",
            json={
                "latitude": 22.55,
                "longitude": 88.35,
                "category": "invalid"
            }
        )

        self.assertEqual(response.status_code, 422)


    def test_provider_unavailable(self):

        with patch(
            f"{ROUTE_MODULE}.get_nearby_facilities",
            new=AsyncMock(
                side_effect=OverpassUnavailableError(
                    "Provider unavailable"
                )
            )
        ):

            response = self.client.post(
                "/api/services/nearby",
                json={
                    "latitude": 22.55,
                    "longitude": 88.35
                }
            )

        self.assertEqual(response.status_code, 503)


    def test_provider_rate_limit(self):

        with patch(
            f"{ROUTE_MODULE}.get_nearby_facilities",
            new=AsyncMock(
                side_effect=OverpassRateLimitError(
                    "Rate limited"
                )
            )
        ):

            response = self.client.post(
                "/api/services/nearby",
                json={
                    "latitude": 22.55,
                    "longitude": 88.35
                }
            )

        self.assertEqual(response.status_code, 429)


if __name__ == "__main__":
    unittest.main()
