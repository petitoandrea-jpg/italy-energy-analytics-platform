"""Idempotent PostgreSQL loader using natural primary-key upserts."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import psycopg

from ingestion.schemas import (
    PowerGenerationRecord,
    SpotPriceRecord,
    WeatherHourlyRecord,
)

UPSERT_SPOT_PRICES_SQL = """
INSERT INTO raw.spot_prices (ts_utc, bidding_zone, price_eur_mwh, ingested_at)
VALUES (%s, %s, %s, NOW())
ON CONFLICT (ts_utc, bidding_zone)
DO UPDATE SET
    price_eur_mwh = EXCLUDED.price_eur_mwh,
    ingested_at   = NOW();
"""

UPSERT_POWER_GENERATION_SQL = """
INSERT INTO raw.power_generation (ts_utc, country, production_type, generation_mw, ingested_at)
VALUES (%s, %s, %s, %s, NOW())
ON CONFLICT (ts_utc, country, production_type)
DO UPDATE SET
    generation_mw = EXCLUDED.generation_mw,
    ingested_at   = NOW();
"""

UPSERT_WEATHER_HOURLY_SQL = """
INSERT INTO raw.weather_hourly (
    ts_utc,
    location_name,
    bidding_zone,
    latitude,
    longitude,
    temperature_2m,
    shortwave_radiation,
    wind_speed_10m,
    ingested_at
)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, NOW())
ON CONFLICT (ts_utc, location_name)
DO UPDATE SET
    bidding_zone        = EXCLUDED.bidding_zone,
    latitude            = EXCLUDED.latitude,
    longitude           = EXCLUDED.longitude,
    temperature_2m      = EXCLUDED.temperature_2m,
    shortwave_radiation = EXCLUDED.shortwave_radiation,
    wind_speed_10m      = EXCLUDED.wind_speed_10m,
    ingested_at         = NOW();
"""


class PostgresLoader:
    """Handles transactional schema initialization and idempotent batch upserts."""

    def __init__(self, dsn: str) -> None:
        self._dsn = dsn

    def init_schema(self, sql_file: Path) -> None:
        """Execute DDL script to ensure the raw schema and tables exist."""
        ddl = sql_file.read_text(encoding="utf-8")
        with psycopg.connect(self._dsn) as conn:
            with conn.cursor() as cur:
                cur.execute(ddl)
            conn.commit()

    def upsert_spot_prices(self, records: Sequence[SpotPriceRecord]) -> int:
        if not records:
            return 0
        rows = [(r.ts_utc, r.bidding_zone, r.price_eur_mwh) for r in records]
        with psycopg.connect(self._dsn) as conn:
            with conn.cursor() as cur:
                cur.executemany(UPSERT_SPOT_PRICES_SQL, rows)
            conn.commit()
        return len(rows)

    def upsert_power_generation(self, records: Sequence[PowerGenerationRecord]) -> int:
        if not records:
            return 0
        rows = [
            (r.ts_utc, r.country, r.production_type, r.generation_mw)
            for r in records
        ]
        with psycopg.connect(self._dsn) as conn:
            with conn.cursor() as cur:
                cur.executemany(UPSERT_POWER_GENERATION_SQL, rows)
            conn.commit()
        return len(rows)

    def upsert_weather_hourly(self, records: Sequence[WeatherHourlyRecord]) -> int:
        if not records:
            return 0
        rows = [
            (
                r.ts_utc,
                r.location_name,
                r.bidding_zone,
                r.latitude,
                r.longitude,
                r.temperature_2m,
                r.shortwave_radiation,
                r.wind_speed_10m,
            )
            for r in records
        ]
        with psycopg.connect(self._dsn) as conn:
            with conn.cursor() as cur:
                cur.executemany(UPSERT_WEATHER_HOURLY_SQL, rows)
            conn.commit()
        return len(rows)
