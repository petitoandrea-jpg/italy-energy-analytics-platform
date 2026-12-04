"""CLI entrypoint for the Italian energy & weather ingestion pipeline."""

from __future__ import annotations

import argparse
import logging
from datetime import date, timedelta
from pathlib import Path

from ingestion.clients import EnergyChartsClient, OpenMeteoClient, iter_date_chunks
from ingestion.config import (
    BIDDING_ZONES,
    GENERATION_COUNTRY,
    WEATHER_LOCATIONS,
    Settings,
)
from ingestion.loader import PostgresLoader
from ingestion.sample_data import generate_sample_datasets

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger("ingestion.main")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    default_end = date.today() - timedelta(days=7)
    parser = argparse.ArgumentParser(
        description="Ingest Italian electricity market & weather data into PostgreSQL."
    )
    parser.add_argument(
        "--mode",
        choices=("live", "sample"),
        default="live",
        help="Use 'live' for real public APIs or 'sample' for deterministic CI/local data.",
    )
    parser.add_argument(
        "--start-date",
        type=date.fromisoformat,
        default=None,
        help="Inclusive start date (YYYY-MM-DD). Overrides --days if provided.",
    )
    parser.add_argument(
        "--end-date",
        type=date.fromisoformat,
        default=default_end,
        help=f"Inclusive end date (YYYY-MM-DD). Defaults to {default_end.isoformat()}.",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=365,
        help="Lookback window in days when --start-date is omitted (default: 365).",
    )
    parser.add_argument(
        "--init-schema",
        action="store_true",
        help="Run sql/init_raw_schema.sql before loading data.",
    )
    return parser.parse_args(argv)


def run_live_ingestion(
    loader: PostgresLoader,
    settings: Settings,
    start_date: date,
    end_date: date,
) -> dict[str, int]:
    totals = {"spot_prices": 0, "power_generation": 0, "weather_hourly": 0}

    with (
        EnergyChartsClient(timeout_seconds=settings.http_timeout_seconds) as energy_client,
        OpenMeteoClient(timeout_seconds=settings.http_timeout_seconds) as weather_client,
    ):
        for chunk_start, chunk_end in iter_date_chunks(
            start_date, end_date, chunk_days=settings.chunk_days
        ):
            logger.info("Fetching chunk %s -> %s", chunk_start, chunk_end)

            for zone in BIDDING_ZONES:
                spot_records = energy_client.fetch_spot_prices(zone, chunk_start, chunk_end)
                totals["spot_prices"] += loader.upsert_spot_prices(spot_records)

            gen_records = energy_client.fetch_power_generation(
                GENERATION_COUNTRY, chunk_start, chunk_end
            )
            totals["power_generation"] += loader.upsert_power_generation(gen_records)

            for location in WEATHER_LOCATIONS:
                weather_records = weather_client.fetch_weather_hourly(
                    location, chunk_start, chunk_end
                )
                totals["weather_hourly"] += loader.upsert_weather_hourly(weather_records)

    return totals


def run_sample_ingestion(
    loader: PostgresLoader,
    start_date: date,
    end_date: date,
) -> dict[str, int]:
    logger.info("Generating deterministic sample dataset for %s -> %s", start_date, end_date)
    spot_records, gen_records, weather_records = generate_sample_datasets(start_date, end_date)
    return {
        "spot_prices": loader.upsert_spot_prices(spot_records),
        "power_generation": loader.upsert_power_generation(gen_records),
        "weather_hourly": loader.upsert_weather_hourly(weather_records),
    }


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    end_date: date = args.end_date
    start_date: date = args.start_date or (end_date - timedelta(days=args.days - 1))

    if start_date > end_date:
        raise ValueError(f"start_date ({start_date}) cannot be after end_date ({end_date}).")

    settings = Settings()
    loader = PostgresLoader(settings.postgres_dsn)

    if args.init_schema:
        sql_path = Path(__file__).resolve().parents[2] / "sql" / "init_raw_schema.sql"
        logger.info("Initializing raw schema from %s", sql_path)
        loader.init_schema(sql_path)

    if args.mode == "live":
        totals = run_live_ingestion(loader, settings, start_date, end_date)
    else:
        totals = run_sample_ingestion(loader, start_date, end_date)

    logger.info(
        "Ingestion completed | spot_prices=%d | power_generation=%d | weather_hourly=%d",
        totals["spot_prices"],
        totals["power_generation"],
        totals["weather_hourly"],
    )


if __name__ == "__main__":
    main()
