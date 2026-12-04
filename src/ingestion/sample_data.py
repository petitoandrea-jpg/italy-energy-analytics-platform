"""Deterministic sample dataset generator for offline CI and quick local smoke tests."""

from __future__ import annotations

import math
from datetime import UTC, date, datetime, timedelta

from ingestion.config import GENERATION_COUNTRY, WEATHER_LOCATIONS
from ingestion.schemas import (
    PowerGenerationRecord,
    SpotPriceRecord,
    WeatherHourlyRecord,
)


def generate_sample_datasets(
    start_date: date,
    end_date: date,
) -> tuple[list[SpotPriceRecord], list[PowerGenerationRecord], list[WeatherHourlyRecord]]:
    """Generate realistic hourly Italian energy & weather series with Duck Curve dynamics."""
    spot_records: list[SpotPriceRecord] = []
    gen_records: list[PowerGenerationRecord] = []
    weather_records: list[WeatherHourlyRecord] = []

    current_ts = datetime(
        start_date.year, start_date.month, start_date.day, 0, 0, tzinfo=UTC
    )
    end_ts = datetime(
        end_date.year, end_date.month, end_date.day, 23, 0, tzinfo=UTC
    )

    hour_idx = 0
    while current_ts <= end_ts:
        h = current_ts.hour
        day_num = hour_idx // 24

        # Diurnal solar curve peaking around 12:00 UTC
        solar_factor = max(0.0, math.sin((h - 5) * math.pi / 14.0)) if 5 <= h <= 19 else 0.0
        wind_factor = 0.5 + 0.35 * math.sin(hour_idx / 19.0) + 0.15 * math.cos(hour_idx / 7.0)
        is_weekend = current_ts.weekday() >= 5
        demand_mult = 0.86 if is_weekend else 1.0

        # Occasional realistic price spike on day 35 evening to trigger Z-score anomaly detection
        spike_eur = 95.0 if (day_num == 35 and 17 <= h <= 20) else 0.0

        # Duck curve: midday solar suppresses price, evening ramp pushes it up
        evening_ramp = 28.0 if 17 <= h <= 21 else 0.0
        morning_peak = 16.0 if 7 <= h <= 10 else 0.0
        solar_depression = -22.0 * solar_factor
        seasonal_wave = 8.0 * math.sin(day_num / 10.0)

        it_north_price = round(
            (114.0 + morning_peak + evening_ramp + solar_depression + seasonal_wave) * demand_mult
            + spike_eur,
            2,
        )
        it_south_price = round(
            it_north_price - (6.5 + 4.0 * wind_factor + 3.0 * solar_factor),
            2,
        )
        de_lu_price = round(
            it_north_price - (22.0 + 10.0 * wind_factor),
            2,
        )

        spot_records.extend(
            [
                SpotPriceRecord(
                    ts_utc=current_ts, bidding_zone="IT-North", price_eur_mwh=it_north_price
                ),
                SpotPriceRecord(
                    ts_utc=current_ts, bidding_zone="IT-South", price_eur_mwh=it_south_price
                ),
                SpotPriceRecord(
                    ts_utc=current_ts, bidding_zone="DE-LU", price_eur_mwh=de_lu_price
                ),
            ]
        )

        solar_mw = round(12500.0 * solar_factor, 1)
        wind_mw = round(4200.0 * max(0.1, wind_factor), 1)
        hydro_mw = round(4600.0 + 600.0 * math.sin(h * math.pi / 12.0), 1)
        geothermal_mw = 620.0
        biomass_mw = 1850.0
        fossil_gas_mw = round(
            max(4500.0, (24000.0 * demand_mult) - solar_mw - wind_mw * 0.8 + evening_ramp * 140.0),
            1,
        )
        coal_mw = 950.0
        total_load_mw = round(
            solar_mw + wind_mw + hydro_mw + geothermal_mw + biomass_mw + fossil_gas_mw + coal_mw,
            1,
        )

        mix = [
            ("Solar", solar_mw),
            ("Wind onshore", wind_mw),
            ("Hydro Run-of-River", hydro_mw),
            ("Geothermal", geothermal_mw),
            ("Biomass", biomass_mw),
            ("Fossil gas", fossil_gas_mw),
            ("Fossil hard coal", coal_mw),
            ("Load", total_load_mw),
        ]
        for prod_type, mw in mix:
            gen_records.append(
                PowerGenerationRecord(
                    ts_utc=current_ts,
                    country=GENERATION_COUNTRY,
                    production_type=prod_type,
                    generation_mw=mw,
                )
            )

        for loc in WEATHER_LOCATIONS:
            temp_offset = 4.5 if loc.bidding_zone == "IT-South" else 0.0
            rad_mult = 1.15 if loc.bidding_zone == "IT-South" else 1.0
            weather_records.append(
                WeatherHourlyRecord(
                    ts_utc=current_ts,
                    location_name=loc.name,
                    bidding_zone=loc.bidding_zone,
                    latitude=loc.latitude,
                    longitude=loc.longitude,
                    temperature_2m=round(
                        14.0 + temp_offset + 5.5 * math.sin((h - 8) * math.pi / 12.0),
                        1,
                    ),
                    shortwave_radiation=round(780.0 * solar_factor * rad_mult, 1),
                    wind_speed_10m=round(12.0 * max(0.1, wind_factor), 1),
                )
            )

        current_ts += timedelta(hours=1)
        hour_idx += 1

    return spot_records, gen_records, weather_records
