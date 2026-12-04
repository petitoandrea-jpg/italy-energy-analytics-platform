-- Fails if any wholesale spot price falls outside European EPEX/GME technical bounds.
select
    market_hour_id,
    ts_utc,
    bidding_zone,
    price_eur_mwh
from {{ ref('fct_hourly_energy_market') }}
where price_eur_mwh < -500.0
   or price_eur_mwh > 4000.0
