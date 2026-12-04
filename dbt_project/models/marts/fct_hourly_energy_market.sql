{{
    config(
        materialized='incremental',
        unique_key='market_hour_id',
        incremental_strategy='delete+insert'
    )
}}

with source_data as (
    select *
    from {{ ref('int_energy_weather_hourly') }}
    {% if is_incremental() %}
    -- 48-hour lookback window safely absorbs late-arriving revisions without full reloads
    where ts_utc >= (
        select coalesce(max(ts_utc), '1900-01-01'::timestamptz) - interval '48 hours'
        from {{ this }}
    )
    {% endif %}
)

select
    market_hour_id,
    ts_utc,
    ts_rome,
    date_rome,
    hour_rome,
    time_band,
    bidding_zone,
    price_eur_mwh,
    total_generation_mw,
    renewable_generation_mw,
    solar_mw,
    wind_mw,
    hydro_mw,
    fossil_gas_mw,
    renewable_share_pct,
    solar_share_pct,
    gas_share_pct,
    weather_location,
    temperature_2m,
    shortwave_radiation,
    wind_speed_10m,
    (price_eur_mwh < 0) as is_negative_price,
    (price_eur_mwh >= 200) as is_high_price_hour,
    ingested_at
from source_data
