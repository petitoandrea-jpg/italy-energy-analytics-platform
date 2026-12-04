with daily_zone as (
    select
        date_rome,
        bidding_zone,
        count(*) as hours_observed,
        round(avg(price_eur_mwh), 2) as avg_price_eur_mwh,
        round(min(price_eur_mwh), 2) as min_price_eur_mwh,
        round(max(price_eur_mwh), 2) as max_price_eur_mwh,
        round(max(price_eur_mwh) - min(price_eur_mwh), 2) as intraday_spread_eur_mwh,
        round(coalesce(stddev_samp(price_eur_mwh), 0), 2) as intraday_stddev_eur_mwh,
        round(avg(price_eur_mwh) filter (where time_band = 'F1'), 2) as avg_f1_price_eur_mwh,
        round(avg(price_eur_mwh) filter (where time_band = 'F2'), 2) as avg_f2_price_eur_mwh,
        round(avg(price_eur_mwh) filter (where time_band = 'F3'), 2) as avg_f3_price_eur_mwh,
        round(avg(renewable_share_pct), 2) as avg_renewable_share_pct,
        round(avg(solar_mw), 2) as avg_solar_mw,
        round(avg(fossil_gas_mw), 2) as avg_fossil_gas_mw,
        round(avg(temperature_2m), 2) as avg_temperature_2m,
        round(avg(shortwave_radiation), 2) as avg_shortwave_radiation,
        sum(case when is_negative_price then 1 else 0 end) as negative_price_hours
    from {{ ref('fct_hourly_energy_market') }}
    group by 1, 2
),

cross_zone_spreads as (
    select
        date_rome,
        round(
            max(case when bidding_zone = 'IT-North' then avg_price_eur_mwh end)
            - max(case when bidding_zone = 'IT-South' then avg_price_eur_mwh end),
            2
        ) as north_south_spread_eur_mwh,
        round(
            max(case when bidding_zone = 'IT-North' then avg_price_eur_mwh end)
            - max(case when bidding_zone = 'DE-LU' then avg_price_eur_mwh end),
            2
        ) as it_north_de_spread_eur_mwh
    from daily_zone
    group by 1
),

with_rolling_stats as (
    select
        d.*,
        round(
            avg(d.avg_price_eur_mwh) over (
                partition by d.bidding_zone
                order by d.date_rome
                rows between 6 preceding and current row
            ),
            2
        ) as rolling_7d_avg_price,
        round(
            avg(d.avg_price_eur_mwh) over (
                partition by d.bidding_zone
                order by d.date_rome
                rows between 29 preceding and current row
            ),
            2
        ) as rolling_30d_avg_price,
        round(
            stddev_samp(d.avg_price_eur_mwh) over (
                partition by d.bidding_zone
                order by d.date_rome
                rows between 29 preceding and current row
            ),
            2
        ) as rolling_30d_volatility,
        s.north_south_spread_eur_mwh,
        s.it_north_de_spread_eur_mwh
    from daily_zone as d
    left join cross_zone_spreads as s
        on d.date_rome = s.date_rome
)

select
    md5(date_rome::text || '|' || bidding_zone) as daily_zone_id,
    date_rome,
    bidding_zone,
    hours_observed,
    avg_price_eur_mwh,
    min_price_eur_mwh,
    max_price_eur_mwh,
    intraday_spread_eur_mwh,
    intraday_stddev_eur_mwh,
    avg_f1_price_eur_mwh,
    avg_f2_price_eur_mwh,
    avg_f3_price_eur_mwh,
    round(avg_f1_price_eur_mwh - avg_f3_price_eur_mwh, 2) as peak_offpeak_spread_eur_mwh,
    avg_renewable_share_pct,
    avg_solar_mw,
    avg_fossil_gas_mw,
    avg_temperature_2m,
    avg_shortwave_radiation,
    negative_price_hours,
    rolling_7d_avg_price,
    rolling_30d_avg_price,
    rolling_30d_volatility,
    round(
        (avg_price_eur_mwh - rolling_30d_avg_price) / nullif(rolling_30d_volatility, 0),
        2
    ) as price_zscore_30d,
    coalesce(
        abs((avg_price_eur_mwh - rolling_30d_avg_price) / nullif(rolling_30d_volatility, 0))
            >= {{ var('spike_zscore_threshold') }},
        false
    ) as is_anomalous_price_day,
    north_south_spread_eur_mwh,
    it_north_de_spread_eur_mwh
from with_rolling_stats
