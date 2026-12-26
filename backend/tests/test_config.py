import os
import unittest

from pathlib import Path
from unittest.mock import patch

from dotenv import dotenv_values
from pydantic import ValidationError

from app.core.config import Settings, get_settings


class TestConfiguration(unittest.TestCase):

    def setUp(self):
        environment = patch.dict(os.environ, {}, clear=True)
        environment.start()
        self.addCleanup(environment.stop)

        get_settings.cache_clear()
        self.addCleanup(get_settings.cache_clear)

    def test_default_configuration(self):
        settings = Settings(_env_file=None)

        self.assertEqual(settings.app_name, "SafeRoute AI API")
        self.assertEqual(settings.app_environment, "development")
        self.assertEqual(settings.ors_alternative_count, 3)

    def test_invalid_routing_timeout(self):
        with self.assertRaises(ValidationError):
            Settings(_env_file=None, ors_timeout=-10)

    def test_invalid_geocoding_timeout(self):
        with self.assertRaises(ValidationError):
            Settings(_env_file=None, geocoding_timeout=0)

    def test_invalid_route_count(self):
        with self.assertRaises(ValidationError):
            Settings(_env_file=None, ors_alternative_count=0)

    def test_invalid_share_factor(self):
        with self.assertRaises(ValidationError):
            Settings(_env_file=None, ors_share_factor=1.5)

    def test_invalid_environment(self):
        with self.assertRaises(ValidationError):
            Settings(_env_file=None, app_environment="invalid")

    def test_invalid_provider_url(self):
        with self.assertRaises(ValidationError):
            Settings(_env_file=None, nominatim_url="invalid-url")

    def test_secret_masking(self):
        settings = Settings(
            _env_file=None,
            ors_api_key="dummy-test-secret"
        )

        self.assertNotIn(
            "dummy-test-secret",
            repr(settings)
        )

        self.assertNotIn(
            "dummy-test-secret",
            settings.model_dump_json()
        )

    def test_environment_override(self):
        with patch.dict(os.environ, {"ORS_TIMEOUT": "45"}):
            settings = Settings(_env_file=None)
            self.assertEqual(settings.ors_timeout, 45.0)

    def test_configuration_cache(self):
        with patch(
            "app.core.config.Settings",
            return_value=Settings(_env_file=None)
        ) as factory:

            self.assertIs(get_settings(), get_settings())
            factory.assert_called_once()

    def test_environment_template(self):
        template = (
            Path(__file__).resolve().parents[1]
            / ".env.example"
        )

        values = dotenv_values(
            template,
            encoding="utf-8-sig"
        )

        expected = {
            name.upper()
            for name in Settings.model_fields
        }

        self.assertEqual(set(values), expected)
        self.assertFalse(values.get("ORS_API_KEY"))

        Settings(_env_file=template)


if __name__ == "__main__":
    unittest.main()
