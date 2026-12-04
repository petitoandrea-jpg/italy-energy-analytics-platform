"""Resilient HTTP API clients for Energy-Charts and Open-Meteo."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

from ingestion.config import (
    ENERGY_CHARTS_BASE_URL,
    OPEN_METEO_ARCHIVE_URL,
    WeatherLocation,
)
from ingestion.schemas import (
    PowerGenerationRecord,
    SpotPriceRecord,
    WeatherHourlyRecord,
)

logger = logging.getLogger(__name__)


def iter_date_chunks(
    start_date: date,
    end_date: date,
    chunk_days: int = 31,
) -> Iterator[tuple[date, date]]:
    """Yield inclusive (chunk_start, chunk_end) date windows."""
    if start_date > end_date:
        raise ValueError("start_date must be less than or equal to end_date.")
    if chunk_days < 1:
        raise ValueError("chunk_days must be at least 1.")

    cursor = start_date
    while cursor <= end_date:
        chunk_end = min(cursor + timedelta(days=chunk_days - 1), end_date)
        yield cursor, chunk_end
        cursor = chunk_end + timedelta(days=1)


def _is_retryable_exception(exc: BaseException) -> bool:
    if isinstance(exc, (httpx.TimeoutException, httpx.NetworkError)):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code in {429, 500, 502, 503, 504}
    return False


class BaseApiClient:
    """Shared HTTP client wrapper with exponential backoff retries."""

    def __init__(self, timeout_seconds: float = 30.0) -> None:
        self._client = httpx.Client(
            timeout=timeout_seconds,
            headers={"User-Agent": "italy-energy-analytics-platform/1.0"},
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> BaseApiClient:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    @retry(
        retry=retry_if_exception(_is_retryable_exception),
        stop=stop_after_attempt(4),
        wait=wait_exponential(multiplier=1, min=1, max=16),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
    def _get_json(self, url: str, params: dict[str, Any]) -> dict[str, Any]:
        response = self._client.get(url, params=params)
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            raise ValueError(f"Expected JSON object from {url}, got {type(payload).__name__}.")
        return payload


class EnergyChartsClient(BaseApiClient):
    """Client for Fraunhofer ISE Energy-Charts public API."""

    def fetch_spot_prices(
        self,
        bidding_zone: str,
        start_date: date,
        end_date: date,
    ) -> list[SpotPriceRecord]:
        url = f"{ENERGY_CHARTS_BASE_URL}/price"
        params = {
            "bzn": bidding_zone,
            "start": start_date.isoformat(),
            "end": end_date.isoformat(),
        }
        payload = self._get_json(url, params=params)
        unix_seconds = payload.get("unix_seconds") or []
        prices = payload.get("price") or []

        records: list[SpotPriceRecord] = []
        for ts_unix, price in zip(unix_seconds, prices, strict=False):
            if price is None:
                continue
            ts_utc = datetime.fromtimestamp(int(ts_unix), tz=UTC)
            records.append(
                SpotPriceRecord(
                    ts_utc=ts_utc,
                    bidding_zone=bidding_zone,
                    price_eur_mwh=float(price),
                )
            )
        return records

    def fetch_power_generation(
        self,
        country: str,
        start_date: date,
        end_date: date,
    ) -> list[PowerGenerationRecord]:
        url = f"{ENERGY_CHARTS_BASE_URL}/public_power"
        params = {
            "country": country,
            "start": start_date.isoformat(),
            "end": end_date.isoformat(),
        }
        payload = self._get_json(url, params=params)
        unix_seconds = payload.get("unix_seconds") or []
        production_types = payload.get("production_types") or []

        timestamps = [datetime.fromtimestamp(int(ts), tz=UTC) for ts in unix_seconds]
        records: list[PowerGenerationRecord] = []

        for series in production_types:
            prod_name = str(series.get("name", "")).strip()
            values = series.get("data") or []
            if not prod_name:
                continue
            for ts_utc, val in zip(timestamps, values, strict=False):
                records.append(
                    PowerGenerationRecord(
                        ts_utc=ts_utc,
                        country=country.lower(),
                        production_type=prod_name,
                        generation_mw=None if val is None else float(val),
                    )
                )
        return records


class OpenMeteoClient(BaseApiClient):
    """Client for Open-Meteo Historical Weather API."""

    def fetch_weather_hourly(
        self,
        location: WeatherLocation,
        start_date: date,
        end_date: date,
    ) -> list[WeatherHourlyRecord]:
        params = {
            "latitude": location.latitude,
            "longitude": location.longitude,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "hourly": "temperature_2m,shortwave_radiation,wind_speed_10m",
            "timezone": "UTC",
        }
        payload = self._get_json(OPEN_METEO_ARCHIVE_URL, params=params)
        hourly = payload.get("hourly") or {}
        times = hourly.get("time") or []
        temps = hourly.get("temperature_2m") or []
        radiations = hourly.get("shortwave_radiation") or []
        winds = hourly.get("wind_speed_10m") or []

        records: list[WeatherHourlyRecord] = []
        for idx, time_str in enumerate(times):
            ts_utc = datetime.fromisoformat(time_str).replace(tzinfo=UTC)
            temp_val = temps[idx] if idx < len(temps) else None
            rad_val = radiations[idx] if idx < len(radiations) else None
            wind_val = winds[idx] if idx < len(winds) else None
            records.append(
                WeatherHourlyRecord(
                    ts_utc=ts_utc,
                    location_name=location.name,
                    bidding_zone=location.bidding_zone,
                    latitude=location.latitude,
                    longitude=location.longitude,
                    temperature_2m=None if temp_val is None else float(temp_val),
                    shortwave_radiation=None if rad_val is None else float(rad_val),
                    wind_speed_10m=None if wind_val is None else float(wind_val),
                )
            )
        return records
