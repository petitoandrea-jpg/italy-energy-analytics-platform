CREATE SCHEMA IF NOT EXISTS raw;

-- 1. Hourly electricity spot prices by bidding zone (Energy-Charts API)
CREATE TABLE IF NOT EXISTS raw.spot_prices (
    ts_utc          TIMESTAMPTZ      NOT NULL,
    bidding_zone    VARCHAR(20)      NOT NULL,
    price_eur_mwh   DOUBLE PRECISION NOT NULL,
    ingested_at     TIMESTAMPTZ      NOT NULL DEFAULT NOW(),
    CONSTRAINT pk_raw_spot_prices PRIMARY KEY (ts_utc, bidding_zone)
);

-- 2. Hourly electricity generation mix in long format (Energy-Charts API)
CREATE TABLE IF NOT EXISTS raw.power_generation (
    ts_utc           TIMESTAMPTZ      NOT NULL,
    country          VARCHAR(10)      NOT NULL,
    production_type  VARCHAR(100)     NOT NULL,
    generation_mw    DOUBLE PRECISION,
    ingested_at      TIMESTAMPTZ      NOT NULL DEFAULT NOW(),
    CONSTRAINT pk_raw_power_generation PRIMARY KEY (ts_utc, country, production_type)
);

-- 3. Hourly weather measurements for reference cities (Open-Meteo API)
CREATE TABLE IF NOT EXISTS raw.weather_hourly (
    ts_utc              TIMESTAMPTZ      NOT NULL,
    location_name       VARCHAR(50)      NOT NULL,
    bidding_zone        VARCHAR(20)      NOT NULL,
    latitude            DOUBLE PRECISION NOT NULL,
    longitude           DOUBLE PRECISION NOT NULL,
    temperature_2m      DOUBLE PRECISION,
    shortwave_radiation DOUBLE PRECISION,
    wind_speed_10m      DOUBLE PRECISION,
    ingested_at         TIMESTAMPTZ      NOT NULL DEFAULT NOW(),
    CONSTRAINT pk_raw_weather_hourly PRIMARY KEY (ts_utc, location_name)
);

CREATE INDEX IF NOT EXISTS idx_raw_spot_prices_ts ON raw.spot_prices (ts_utc);
CREATE INDEX IF NOT EXISTS idx_raw_power_gen_ts   ON raw.power_generation (ts_utc);
CREATE INDEX IF NOT EXISTS idx_raw_weather_ts     ON raw.weather_hourly (ts_utc);
