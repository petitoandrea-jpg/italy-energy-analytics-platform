with actual_gen as (
    select
        ts_utc,
        production_type,
        energy_category,
        greatest(generation_mw, 0) as generation_mw
    from {{ ref('stg_power_generation') }}
    where country = 'it'
      and is_actual_generation
),

aggregated as (
    select
        ts_utc,
        round(sum(generation_mw), 2) as total_generation_mw,
        round(
            sum(case when energy_category = 'renewable' then generation_mw else 0 end),
            2
        ) as renewable_generation_mw,
        round(
            sum(case when lower(production_type) = 'solar' then generation_mw else 0 end),
            2
        ) as solar_mw,
        round(
            sum(case when lower(production_type) like 'wind%' then generation_mw else 0 end),
            2
        ) as wind_mw,
        round(
            sum(case when lower(production_type) like 'hydro%' then generation_mw else 0 end),
            2
        ) as hydro_mw,
        round(
            sum(case when lower(production_type) = 'fossil gas' then generation_mw else 0 end),
            2
        ) as fossil_gas_mw,
        round(
            sum(
                case
                    when energy_category = 'fossil' and lower(production_type) <> 'fossil gas'
                        then generation_mw
                    else 0
                end
            ),
            2
        ) as other_fossil_mw
    from actual_gen
    group by 1
)

select
    ts_utc,
    total_generation_mw,
    renewable_generation_mw,
    solar_mw,
    wind_mw,
    hydro_mw,
    fossil_gas_mw,
    other_fossil_mw,
    round(
        (renewable_generation_mw / nullif(total_generation_mw, 0)) * 100.0,
        2
    ) as renewable_share_pct,
    round(
        (solar_mw / nullif(total_generation_mw, 0)) * 100.0,
        2
    ) as solar_share_pct,
    round(
        (fossil_gas_mw / nullif(total_generation_mw, 0)) * 100.0,
        2
    ) as gas_share_pct
from aggregated
