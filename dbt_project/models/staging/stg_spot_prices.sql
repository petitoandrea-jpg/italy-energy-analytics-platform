with ranked as (
    select
        ts_utc,
        bidding_zone,
        round(price_eur_mwh::numeric, 2) as price_eur_mwh,
        ingested_at,
        row_number() over (
            partition by ts_utc, bidding_zone
            order by ingested_at desc
        ) as rn
    from {{ source('raw_energy', 'spot_prices') }}
)

select
    md5(ts_utc::text || '|' || bidding_zone) as spot_price_id,
    date_trunc('hour', ts_utc) as ts_utc,
    (date_trunc('hour', ts_utc) at time zone 'Europe/Rome') as ts_rome,
    (date_trunc('hour', ts_utc) at time zone 'Europe/Rome')::date as date_rome,
    extract(hour from (date_trunc('hour', ts_utc) at time zone 'Europe/Rome'))::int as hour_rome,
    bidding_zone,
    price_eur_mwh,
    ingested_at
from ranked
where rn = 1
