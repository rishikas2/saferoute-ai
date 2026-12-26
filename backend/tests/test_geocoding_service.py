import asyncio
import unittest

from collections import OrderedDict
from unittest.mock import AsyncMock, patch

import httpx

from app.core.config import Settings
from app.services import geocoding_service


class TestGeocodingService(unittest.IsolatedAsyncioTestCase):

    def setUp(self):

        geocoding_service._cache = OrderedDict()
        geocoding_service._request_lock = asyncio.Lock()
        geocoding_service._last_request = 0.0

        self.settings = Settings(
            _env_file=None,
            nominatim_url="https://geocoder.example/search",
            geocoding_result_limit=5,
            geocoding_timeout=15.0,
            geocoding_cache_ttl=86400,
            geocoding_cache_limit=500,
            geocoding_country_codes="in",
            geocoding_language="en"
        )

        self.sample_data = [
            {
                "place_id": 12345,
                "name": "Victoria Memorial",
                "display_name": "Victoria Memorial, Kolkata",
                "lat": "22.5449558",
                "lon": "88.3425545",
                "type": "museum"
            }
        ]

        settings_patch = patch.object(
            geocoding_service,
            "get_settings",
            return_value=self.settings
        )

        settings_patch.start()
        self.addCleanup(settings_patch.stop)

        client_patch = patch.object(
            geocoding_service.httpx,
            "AsyncClient"
        )

        self.client_class = client_patch.start()
        self.addCleanup(client_patch.stop)

        self.client = AsyncMock()

        self.client_class.return_value.__aenter__.return_value = (
            self.client
        )

    def mock_response(self, data, status=200):

        self.client.get.return_value = httpx.Response(
            status,
            json=data,
            request=httpx.Request(
                "GET",
                str(self.settings.nominatim_url)
            )
        )

    async def test_successful_search(self):

        self.mock_response(self.sample_data)

        results = await geocoding_service.search_destination(
            "Victoria Memorial"
        )

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["name"], "Victoria Memorial")
        self.assertAlmostEqual(results[0]["latitude"], 22.5449558)
        self.assertAlmostEqual(results[0]["longitude"], 88.3425545)

    async def test_cache_reuse(self):

        self.mock_response(self.sample_data)

        first = await geocoding_service.search_destination(
            "Victoria Memorial"
        )

        second = await geocoding_service.search_destination(
            " victoria memorial "
        )

        self.assertEqual(first, second)
        self.client.get.assert_awaited_once()

    async def test_empty_search_results(self):

        self.mock_response([])

        results = await geocoding_service.search_destination(
            "Unknown place"
        )

        self.assertEqual(results, [])

    async def test_configuration_parameters(self):

        self.mock_response(self.sample_data)

        await geocoding_service.search_destination(
            "Victoria Memorial"
        )

        args, kwargs = self.client.get.call_args

        self.assertEqual(
            args[0],
            str(self.settings.nominatim_url)
        )

        self.assertEqual(kwargs["params"]["countrycodes"], "in")
        self.assertEqual(kwargs["params"]["limit"], 5)
        self.assertEqual(kwargs["params"]["accept-language"], "en")

    async def test_provider_failure(self):

        self.mock_response(
            {"error": "Service unavailable"},
            status=503
        )

        with self.assertRaises(httpx.HTTPStatusError):

            await geocoding_service.search_destination(
                "Victoria Memorial"
            )

        self.assertEqual(len(geocoding_service._cache), 0)


if __name__ == "__main__":
    unittest.main()
