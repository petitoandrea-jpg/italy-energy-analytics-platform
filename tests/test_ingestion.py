"""Unit tests for schemas, date chunking, HTTP clients, and sample generator."""

from __future__ import annotations

from datetime import UTC, date, datetime

import httpx
import pytest
import respx
from pydantic import ValidationError

from ingestion.clients import EnergyChartsClient, OpenMeteoClient, iter_date_chunks
from ingestion.config import ENERGY_CHARTS_BASE_URL, OPEN_METEO_ARCHIVE_URL, WEATHER_LOCATIONS
from ingestion.sample_data import generate_sample_datasets
from ingestion.schemas import SpotPriceRecord, WeatherHourlyRecord


def test_iter_date_chunks_splits_inclusively() -> None:
    chunks = list(iter_date_chunks(date(2025, 1, 1), date(2025, 2, 5), chunk_days=15))
    assert chunks == [
        (date(2025, 1, 1), date(2025, 1, 15)),
        (date(2025, 1, 16), date(2025, 1, 30)),
        (date(2025, 1, 31), date(2025, 2, 5)),
    ]


def test_iter_date_chunks_rejects_inverted_range() -> None:
    with pytest.raises(ValueError, match="start_date"):
        list(iter_date_chunks(date(2025, 3, 10), date(2025, 3, 1)))


def test_spot_price_schema_normalizes_utc_and_rejects_outliers() -> None:
    rec = SpotPriceRecord(
        ts_utc=datetime(2025, 6, 1, 12, 0),
        bidding_zone="IT-North",
        price_eur_mwh=115.5,
    )
    assert rec.ts_utc.tzinfo == UTC

    with pytest.raises(ValidationError):
        SpotPriceRecord(
            ts_utc=datetime(2025, 6, 1, 12, 0, tzinfo=UTC),
            bidding_zone="IT-North",
            price_eur_mwh=9999.0,
        )


def test_weather_schema_rejects_negative_radiation() -> None:
    with pytest.raises(ValidationError):
        WeatherHourlyRecord(
            ts_utc=datetime(2025, 6, 1, 12, 0, tzinfo=UTC),
            location_name="Milan",
            bidding_zone="IT-North",
            latitude=45.4642,
            longitude=9.19,
            shortwave_radiation=-10.0,
        )


@respx.mock
def test_energy_charts_client_parses_spot_and_skips_nulls() -> None:
    respx.get(f"{ENERGY_CHARTS_BASE_URL}/price").mock(
        return_value=httpx.Response(
            200,
            json={
                "unix_seconds": [1735689600, 1735693200, 1735696800],
                "price": [110.25, None, 105.80],
            },
        )
    )

    with EnergyChartsClient() as client:
        records = client.fetch_spot_prices("IT-North", date(2025, 1, 1), date(2025, 1, 1))

    assert len(records) == 2
    assert records[0].price_eur_mwh == 110.25
    assert records[1].price_eur_mwh == 105.80
    assert records[0].ts_utc == datetime(2025, 1, 1, 0, 0, tzinfo=UTC)


@respx.mock
def test_energy_charts_client_parses_power_generation() -> None:
    respx.get(f"{ENERGY_CHARTS_BASE_URL}/public_power").mock(
        return_value=httpx.Response(
            200,
            json={
                "unix_seconds": [1735689600, 1735693200],
                "production_types": [
                    {"name": "Solar", "data": [0.0, 150.5]},
                    {"name": "Fossil gas", "data": [14000.0, None]},
                ],
            },
        )
    )

    with EnergyChartsClient() as client:
        records = client.fetch_power_generation("it", date(2025, 1, 1), date(2025, 1, 1))

    assert len(records) == 4
    assert records[1].production_type == "Solar"
    assert records[1].generation_mw == 150.5
    assert records[3].generation_mw is None


@respx.mock
def test_open_meteo_client_parses_hourly_weather() -> None:
    respx.get(OPEN_METEO_ARCHIVE_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "hourly": {
                    "time": ["2025-01-01T00:00", "2025-01-01T01:00"],
                    "temperature_2m": [5.1, 4.8],
                    "shortwave_radiation": [0.0, 0.0],
                    "wind_speed_10m": [7.2, 6.9],
                }
            },
        )
    )

    with OpenMeteoClient() as client:
        records = client.fetch_weather_hourly(
            WEATHER_LOCATIONS[0], date(2025, 1, 1), date(2025, 1, 1)
        )

    assert len(records) == 2
    assert records[0].location_name == "Milan"
    assert records[0].bidding_zone == "IT-North"
    assert records[0].temperature_2m == 5.1


def test_sample_generator_produces_continuous_multi_zone_data() -> None:
    spot, gen, weather = generate_sample_datasets(date(2025, 1, 1), date(2025, 1, 3))
    # 3 days * 24 hours = 72 hours
    assert len(spot) == 72 * 3
    assert len(gen) == 72 * 8
    assert len(weather) == 72 * 2
