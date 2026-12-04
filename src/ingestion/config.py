"""Configuration and domain constants for the energy ingestion pipeline."""

from __future__ import annotations

from dataclasses import dataclass

from pydantic_settings import BaseSettings, SettingsConfigDict


@dataclass(frozen=True)
class WeatherLocation:
    """Reference weather station mapped to an electricity bidding zone."""

    name: str
    bidding_zone: str
    latitude: float
    longitude: float


BIDDING_ZONES: tuple[str, ...] = ("IT-North", "IT-South", "DE-LU")
GENERATION_COUNTRY: str = "it"

WEATHER_LOCATIONS: tuple[WeatherLocation, ...] = (
    WeatherLocation(
        name="Milan",
        bidding_zone="IT-North",
        latitude=45.4642,
        longitude=9.1900,
    ),
    WeatherLocation(
        name="Naples",
        bidding_zone="IT-South",
        latitude=40.8518,
        longitude=14.2681,
    ),
)

ENERGY_CHARTS_BASE_URL: str = "https://api.energy-charts.info"
OPEN_METEO_ARCHIVE_URL: str = "https://archive-api.open-meteo.com/v1/archive"


class Settings(BaseSettings):
    """Database and runtime settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    postgres_user: str = "energy_user"
    postgres_password: str = "energy_pass_dev"
    postgres_db: str = "energy_analytics"
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    http_timeout_seconds: float = 30.0
    chunk_days: int = 31

    @property
    def postgres_dsn(self) -> str:
        """Build a psycopg v3 connection string."""
        return (
            f"host={self.postgres_host} "
            f"port={self.postgres_port} "
            f"dbname={self.postgres_db} "
            f"user={self.postgres_user} "
            f"password={self.postgres_password}"
        )
