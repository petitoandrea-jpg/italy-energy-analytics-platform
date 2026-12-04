-- Fails if any bidding zone has an hourly gap larger than 1 hour in UTC
-- (operating in UTC avoids false positives during Europe/Rome DST transitions).
with ordered as (
    select
        bidding_zone,
        ts_utc,
        lead(ts_utc) over (partition by bidding_zone order by ts_utc) as next_ts_utc
    from {{ ref('stg_spot_prices') }}
)

select
    bidding_zone,
    ts_utc,
    next_ts_utc,
    (next_ts_utc - ts_utc) as gap_duration
from ordered
where next_ts_utc is not null
  and (next_ts_utc - ts_utc) > interval '1 hour'
