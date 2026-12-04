with hourly_agg as (
    select
        date_trunc('hour', ts_utc) as ts_utc,
        lower(country) as country,
        trim(production_type) as production_type,
        round(avg(generation_mw)::numeric, 2) as generation_mw,
        max(ingested_at) as ingested_at
    from {{ source('raw_energy', 'power_generation') }}
    where generation_mw is not null
    group by 1, 2, 3
),

classified as (
    select
        md5(ts_utc::text || '|' || country || '|' || production_type) as power_gen_id,
        ts_utc,
        country,
        production_type,
        generation_mw,
        case
            when lower(production_type) like '%load%'
              or lower(production_type) like '%share%'
              or lower(production_type) like '%trading%'
              or lower(production_type) like '%consumption%'
              or lower(production_type) like '%import%'
              or lower(production_type) like '%export%'
              then 'system_metric'
            when lower(production_type) in (
                'solar',
                'wind onshore',
                'wind offshore',
                'hydro run-of-river',
                'hydro water reservoir',
                'geothermal',
                'biomass',
                'waste'
            ) then 'renewable'
            when lower(production_type) like '%pumped storage%'
              or lower(production_type) like '%battery%'
              then 'storage'
            when lower(production_type) like 'fossil%'
              then 'fossil'
            else 'other_generation'
        end as energy_category,
        ingested_at
    from hourly_agg
)

select
    power_gen_id,
    ts_utc,
    country,
    production_type,
    generation_mw,
    energy_category,
    (energy_category = 'renewable') as is_renewable,
    (energy_category <> 'system_metric') as is_actual_generation,
    ingested_at
from classified
