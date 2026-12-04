-- Fails if calculated renewable generation share falls outside [0, 100]%.
select
    ts_utc,
    total_generation_mw,
    renewable_generation_mw,
    renewable_share_pct
from {{ ref('int_generation_hourly_pivoted') }}
where renewable_share_pct < 0.0
   or renewable_share_pct > 100.0
