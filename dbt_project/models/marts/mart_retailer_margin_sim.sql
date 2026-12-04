with monthly_spot as (
    select
        date_trunc('month', date_rome)::date as month_start_rome,
        bidding_zone,
        count(*) as total_hours,
        round(avg(price_eur_mwh), 2) as simple_avg_spot_eur_mwh,
        round(avg(price_eur_mwh) filter (where time_band = 'F1'), 2) as avg_f1_eur_mwh,
        round(avg(price_eur_mwh) filter (where time_band = 'F2'), 2) as avg_f2_eur_mwh,
        round(avg(price_eur_mwh) filter (where time_band = 'F3'), 2) as avg_f3_eur_mwh,
        round(avg(renewable_share_pct), 2) as avg_renewable_share_pct
    from {{ ref('fct_hourly_energy_market') }}
    where bidding_zone in ('IT-North', 'IT-South')
    group by 1, 2
),

monthly_anomalies as (
    select
        date_trunc('month', date_rome)::date as month_start_rome,
        bidding_zone,
        sum(case when is_anomalous_price_day then 1 else 0 end) as anomalous_days_count,
        round(avg(rolling_30d_volatility), 2) as avg_30d_volatility
    from {{ ref('mart_daily_pricing_risk') }}
    where bidding_zone in ('IT-North', 'IT-South')
    group by 1, 2
),

simulated as (
    select
        m.month_start_rome,
        m.bidding_zone,
        m.total_hours,
        {{ var('retail_fixed_price_eur_mwh') }}::numeric(10, 2) as fixed_tariff_eur_mwh,
        m.simple_avg_spot_eur_mwh,
        -- Typical residential/SME load profile weighting: 40% F1, 30% F2, 30% F3
        round(
            (coalesce(m.avg_f1_eur_mwh, m.simple_avg_spot_eur_mwh) * 0.40)
            + (coalesce(m.avg_f2_eur_mwh, m.simple_avg_spot_eur_mwh) * 0.30)
            + (coalesce(m.avg_f3_eur_mwh, m.simple_avg_spot_eur_mwh) * 0.30),
            2
        ) as weighted_procurement_cost_eur_mwh,
        m.avg_renewable_share_pct,
        coalesce(a.anomalous_days_count, 0) as anomalous_days_count,
        a.avg_30d_volatility
    from monthly_spot as m
    left join monthly_anomalies as a
        on m.month_start_rome = a.month_start_rome
       and m.bidding_zone = a.bidding_zone
)

select
    md5(month_start_rome::text || '|' || bidding_zone) as monthly_zone_id,
    month_start_rome,
    bidding_zone,
    total_hours,
    fixed_tariff_eur_mwh,
    simple_avg_spot_eur_mwh,
    weighted_procurement_cost_eur_mwh,
    round(
        weighted_procurement_cost_eur_mwh - simple_avg_spot_eur_mwh,
        2
    ) as profile_shaping_cost_eur_mwh,
    round(
        fixed_tariff_eur_mwh - weighted_procurement_cost_eur_mwh,
        2
    ) as gross_margin_eur_mwh,
    round(
        ((fixed_tariff_eur_mwh - weighted_procurement_cost_eur_mwh)
         / nullif(fixed_tariff_eur_mwh, 0)) * 100.0,
        2
    ) as gross_margin_pct,
    avg_renewable_share_pct,
    anomalous_days_count,
    avg_30d_volatility,
    case
        when (fixed_tariff_eur_mwh - weighted_procurement_cost_eur_mwh) < 5.0
            then 'MARGIN_COMPRESSION'
        when (fixed_tariff_eur_mwh - weighted_procurement_cost_eur_mwh) < 15.0
            then 'WATCH'
        else 'HEALTHY'
    end as risk_status
from simulated
