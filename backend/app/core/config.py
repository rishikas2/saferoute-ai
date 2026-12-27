from pydantic import field_validator
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, HttpUrl
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8-sig",
        case_sensitive=False,
        extra="ignore",
        hide_input_in_errors=True
    )

    # Application configuration
    app_name: str = "SafeRoute AI API"
    app_version: str = "0.1.0"
    app_description: str = (
        "Safety-aware navigation and journey support"
    )

    app_environment: Literal[
        "development",
        "testing",
        "production"
    ] = "development"

    # Frontend connectivity
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173"
        ]
    )

    # Geocoding configuration
    nominatim_url: HttpUrl = (
        "https://nominatim.openstreetmap.org/search"
    )

    nominatim_user_agent: str = (
        "SafeRouteAI/0.1 (Academic Project)"
    )

    geocoding_timeout: float = Field(
        default=15.0,
        gt=0
    )

    geocoding_cache_ttl: int = Field(
        default=86400,
        ge=0
    )

    geocoding_cache_limit: int = Field(
        default=500,
        ge=1
    )

    geocoding_result_limit: int = Field(
        default=5,
        ge=1,
        le=20
    )

    geocoding_request_interval: float = Field(
        default=1.1,
        ge=1.0
    )

    geocoding_country_codes: str = "in"
    geocoding_language: str = "en"

    # External routing baseline and fallback
    overpass_url: HttpUrl = HttpUrl(
        "https://overpass.private.coffee/api/interpreter"
    )

    overpass_fallback_url: HttpUrl | None = None

    @field_validator("overpass_fallback_url", mode="before")
    @classmethod
    def normalize_overpass_fallback_url(cls, value):
        if isinstance(value, str) and not value.strip():
            return None
        return value

    database_url: SecretStr | None = None

    ors_api_key: SecretStr | None = None

    ors_url: HttpUrl = (
        "https://api.heigit.org/openrouteservice"
        "/v2/directions/foot-walking/geojson"
    )

    ors_timeout: float = Field(
        default=30.0,
        gt=0
    )

    ors_alternative_count: int = Field(
        default=3,
        ge=1,
        le=3
    )

    ors_weight_factor: float = Field(
        default=1.6,
        ge=1.0
    )

    ors_share_factor: float = Field(
        default=0.8,
        ge=0.0,
        le=1.0
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
