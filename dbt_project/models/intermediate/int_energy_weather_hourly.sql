with prices as (
    select * from {{ ref('stg_spot_prices') }}
),

gen as (
    select * from {{ ref('int_generation_hourly_pivoted') }}
),

weather as (
    select * from {{ ref('stg_weather_hourly') }}
)

select
    p.spot_price_id as market_hour_id,
    p.ts_utc,
    p.ts_rome,
    p.date_rome,
    p.hour_rome,
    extract(isodow from p.ts_rome)::int as day_of_week_iso,
    case
        when extract(isodow from p.ts_rome) between 1 and 5
             and p.hour_rome between 8 and 18
            then 'F1'
        when (
            extract(isodow from p.ts_rome) between 1 and 5
            and (p.hour_rome = 7 or p.hour_rome between 19 and 22)
        )
          or (
            extract(isodow from p.ts_rome) = 6
            and p.hour_rome between 7 and 22
        )
            then 'F2'
        else 'F3'
    end as time_band,
    p.bidding_zone,
    p.price_eur_mwh,
    case when p.bidding_zone like 'IT-%' then g.total_generation_mw end as total_generation_mw,
    case when p.bidding_zone like 'IT-%' then g.renewable_generation_mw end as renewable_generation_mw,
    case when p.bidding_zone like 'IT-%' then g.solar_mw end as solar_mw,
    case when p.bidding_zone like 'IT-%' then g.wind_mw end as wind_mw,
    case when p.bidding_zone like 'IT-%' then g.hydro_mw end as hydro_mw,
    case when p.bidding_zone like 'IT-%' then g.fossil_gas_mw end as fossil_gas_mw,
    case when p.bidding_zone like 'IT-%' then g.renewable_share_pct end as renewable_share_pct,
    case when p.bidding_zone like 'IT-%' then g.solar_share_pct end as solar_share_pct,
    case when p.bidding_zone like 'IT-%' then g.gas_share_pct end as gas_share_pct,
    w.location_name as weather_location,
    w.temperature_2m,
    w.shortwave_radiation,
    w.wind_speed_10m,
    p.ingested_at
from prices as p
left join gen as g
    on p.ts_utc = g.ts_utc
left join weather as w
    on p.ts_utc = w.ts_utc
   and p.bidding_zone = w.bidding_zone
