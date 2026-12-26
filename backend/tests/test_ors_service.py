import unittest

from unittest.mock import AsyncMock, patch

import httpx

from app.core.config import Settings
from app.services import ors_service


class TestORSService(unittest.IsolatedAsyncioTestCase):

    def setUp(self):

        self.settings = Settings(
            _env_file=None,
            ors_api_key="test-key",
            ors_url="https://routing.example/directions",
            ors_timeout=30.0,
            ors_alternative_count=3,
            ors_weight_factor=1.6,
            ors_share_factor=0.8
        )

        self.coordinates = (
            22.5553,
            88.3500,
            22.5449558,
            88.3425545
        )

        self.geometry = {
            "type": "LineString",
            "coordinates": [
                [88.3500, 22.5553],
                [88.3425545, 22.5449558]
            ]
        }

        self.sample_feature = {
            "type": "Feature",
            "properties": {
                "summary": {
                    "distance": 2340,
                    "duration": 1686
                }
            },
            "geometry": self.geometry
        }

        settings_patch = patch.object(
            ors_service,
            "get_settings",
            return_value=self.settings
        )

        settings_patch.start()
        self.addCleanup(settings_patch.stop)

        client_patch = patch.object(
            ors_service.httpx,
            "AsyncClient"
        )

        self.client_class = client_patch.start()
        self.addCleanup(client_patch.stop)

        self.client = AsyncMock()

        self.client_class.return_value.__aenter__.return_value = (
            self.client
        )

    def mock_response(self, data, status=200):

        self.client.post.return_value = httpx.Response(
            status,
            json=data,
            request=httpx.Request(
                "POST",
                str(self.settings.ors_url)
            )
        )

    async def test_successful_route(self):

        self.mock_response({
            "features": [self.sample_feature]
        })

        routes = await ors_service.generate_ors_walking_routes(
            *self.coordinates
        )

        self.assertEqual(len(routes), 1)
        self.assertEqual(routes[0]["distance_m"], 2340)
        self.assertEqual(routes[0]["distance_km"], 2.34)
        self.assertEqual(routes[0]["duration_minutes"], 28.1)
        self.assertEqual(routes[0]["geometry"], self.geometry)

    async def test_multiple_routes(self):

        self.mock_response({
            "features": [
                self.sample_feature,
                self.sample_feature,
                self.sample_feature
            ]
        })

        routes = await ors_service.generate_ors_walking_routes(
            *self.coordinates
        )

        self.assertEqual(len(routes), 3)

        self.assertEqual(
            [route["id"] for route in routes],
            [1, 2, 3]
        )

    async def test_empty_routes(self):

        self.mock_response({"features": []})

        routes = await ors_service.generate_ors_walking_routes(
            *self.coordinates
        )

        self.assertEqual(routes, [])

    async def test_configuration_parameters(self):

        self.mock_response({
            "features": [self.sample_feature]
        })

        await ors_service.generate_ors_walking_routes(
            *self.coordinates
        )

        args, kwargs = self.client.post.call_args

        self.assertEqual(
            args[0],
            str(self.settings.ors_url)
        )

        self.assertEqual(
            kwargs["json"]["alternative_routes"]["target_count"],
            3
        )

        self.assertEqual(
            kwargs["json"]["coordinates"],
            [
                [88.3500, 22.5553],
                [88.3425545, 22.5449558]
            ]
        )

        self.client_class.assert_called_once_with(
            timeout=30.0
        )

    async def test_missing_api_key(self):

        self.settings.ors_api_key = None

        with self.assertRaises(RuntimeError):

            await ors_service.generate_ors_walking_routes(
                *self.coordinates
            )

        self.client_class.assert_not_called()

    async def test_provider_failure(self):

        self.mock_response(
            {"error": "Service unavailable"},
            status=503
        )

        with self.assertRaises(httpx.HTTPStatusError):

            await ors_service.generate_ors_walking_routes(
                *self.coordinates
            )

    async def test_provider_timeout(self):

        self.client.post.side_effect = httpx.ReadTimeout(
            "Provider request timed out"
        )

        with self.assertRaises(httpx.ReadTimeout):

            await ors_service.generate_ors_walking_routes(
                *self.coordinates
            )


if __name__ == "__main__":
    unittest.main()
