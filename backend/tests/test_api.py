import unittest

from fastapi.testclient import TestClient

from main import app
from app.core.config import get_settings


class TestAPI(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app)
        self.settings = get_settings()
        self.addCleanup(self.client.close)

    def test_root_endpoint(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "running")

    def test_health_endpoint(self):
        response = self.client.get("/api/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "healthy")

    def test_application_metadata(self):
        response = self.client.get("/openapi.json")

        self.assertEqual(response.status_code, 200)

        info = response.json()["info"]

        self.assertEqual(info["title"], self.settings.app_name)
        self.assertEqual(info["version"], self.settings.app_version)

    def test_endpoint_registration(self):
        response = self.client.get("/openapi.json")

        paths = response.json()["paths"]

        expected = [
            "/",
            "/api/health",
            "/api/geocode/search",
            "/api/routes/walking"
        ]

        for path in expected:
            self.assertIn(path, paths)

    def test_allowed_cors_origin(self):
        origin = self.settings.cors_origins[0]

        response = self.client.options(
            "/api/health",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "GET"
            }
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.headers.get("access-control-allow-origin"),
            origin
        )

    def test_disallowed_cors_origin(self):
        response = self.client.options(
            "/api/health",
            headers={
                "Origin": "https://untrusted.example",
                "Access-Control-Request-Method": "GET"
            }
        )

        self.assertEqual(response.status_code, 400)

        self.assertNotIn(
            "access-control-allow-origin",
            response.headers
        )

    def test_invalid_search_query(self):
        response = self.client.get(
            "/api/geocode/search",
            params={"q": "a"}
        )

        self.assertEqual(response.status_code, 422)

    def test_missing_search_query(self):
        response = self.client.get("/api/geocode/search")

        self.assertEqual(response.status_code, 422)

    def test_invalid_latitude(self):
        response = self.client.get(
            "/api/routes/walking",
            params={
                "start_lat": 100,
                "start_lon": 88.35,
                "end_lat": 22.54,
                "end_lon": 88.34
            }
        )

        self.assertEqual(response.status_code, 422)

    def test_invalid_longitude(self):
        response = self.client.get(
            "/api/routes/walking",
            params={
                "start_lat": 22.55,
                "start_lon": 200,
                "end_lat": 22.54,
                "end_lon": 88.34
            }
        )

        self.assertEqual(response.status_code, 422)

    def test_missing_routing_parameters(self):
        response = self.client.get("/api/routes/walking")

        self.assertEqual(response.status_code, 422)

    def test_identical_start_and_destination(self):
        response = self.client.get(
            "/api/routes/walking",
            params={
                "start_lat": 22.55,
                "start_lon": 88.35,
                "end_lat": 22.55,
                "end_lon": 88.35
            }
        )

        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
