with ranked as (
    select
        date_trunc('hour', ts_utc) as ts_utc,
        trim(location_name) as location_name,
        trim(bidding_zone) as bidding_zone,
        latitude,
        longitude,
        round(temperature_2m::numeric, 2) as temperature_2m,
        round(shortwave_radiation::numeric, 2) as shortwave_radiation,
        round(wind_speed_10m::numeric, 2) as wind_speed_10m,
        ingested_at,
        row_number() over (
            partition by date_trunc('hour', ts_utc), trim(location_name)
            order by ingested_at desc
        ) as rn
    from {{ source('raw_energy', 'weather_hourly') }}
)

select
    md5(ts_utc::text || '|' || location_name) as weather_id,
    ts_utc,
    location_name,
    bidding_zone,
    latitude,
    longitude,
    temperature_2m,
    shortwave_radiation,
    wind_speed_10m,
    ingested_at
from ranked
where rn = 1
