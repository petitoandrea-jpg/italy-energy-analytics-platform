"""Pydantic v2 data contracts enforcing schema quality before database loading."""

from __future__ import annotations

import math
from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _ensure_finite_optional(value: float | None) -> float | None:
    if value is not None and not math.isfinite(value):
        raise ValueError("Numeric measurement must be finite.")
    return value


class SpotPriceRecord(BaseModel):
    """Validated hourly electricity spot price record."""

    model_config = ConfigDict(frozen=True)

    ts_utc: datetime
    bidding_zone: str = Field(min_length=2, max_length=20)
    price_eur_mwh: float = Field(ge=-500.0, le=4000.0)

    @field_validator("ts_utc")
    @classmethod
    def normalize_ts(cls, v: datetime) -> datetime:
        return _ensure_utc(v)

    @field_validator("price_eur_mwh")
    @classmethod
    def check_finite_price(cls, v: float) -> float:
        if not math.isfinite(v):
            raise ValueError("price_eur_mwh must be finite.")
        return v


class PowerGenerationRecord(BaseModel):
    """Validated electricity generation measurement for a single production source."""

    model_config = ConfigDict(frozen=True)

    ts_utc: datetime
    country: str = Field(min_length=2, max_length=10)
    production_type: str = Field(min_length=1, max_length=100)
    generation_mw: float | None = None

    @field_validator("ts_utc")
    @classmethod
    def normalize_ts(cls, v: datetime) -> datetime:
        return _ensure_utc(v)

    @field_validator("generation_mw")
    @classmethod
    def check_finite_mw(cls, v: float | None) -> float | None:
        return _ensure_finite_optional(v)


class WeatherHourlyRecord(BaseModel):
    """Validated hourly meteorological observation for a reference location."""

    model_config = ConfigDict(frozen=True)

    ts_utc: datetime
    location_name: str = Field(min_length=1, max_length=50)
    bidding_zone: str = Field(min_length=2, max_length=20)
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    temperature_2m: float | None = Field(default=None, ge=-60.0, le=60.0)
    shortwave_radiation: float | None = Field(default=None, ge=0.0, le=1500.0)
    wind_speed_10m: float | None = Field(default=None, ge=0.0, le=250.0)

    @field_validator("ts_utc")
    @classmethod
    def normalize_ts(cls, v: datetime) -> datetime:
        return _ensure_utc(v)

    @field_validator("temperature_2m", "shortwave_radiation", "wind_speed_10m")
    @classmethod
    def check_finite_weather(cls, v: float | None) -> float | None:
        return _ensure_finite_optional(v)
