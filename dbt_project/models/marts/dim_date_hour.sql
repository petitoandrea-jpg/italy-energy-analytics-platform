with distinct_hours as (
    select distinct
        ts_utc,
        ts_rome,
        date_rome,
        hour_rome
    from {{ ref('stg_spot_prices') }}
)

select
    ts_utc,
    ts_rome,
    date_rome,
    extract(year from ts_rome)::int as year_rome,
    extract(month from ts_rome)::int as month_rome,
    extract(day from ts_rome)::int as day_rome,
    hour_rome,
    extract(isodow from ts_rome)::int as day_of_week_iso,
    trim(to_char(ts_rome, 'Day')) as day_name,
    (extract(isodow from ts_rome) in (6, 7)) as is_weekend,
    case
        when extract(isodow from ts_rome) between 1 and 5
             and hour_rome between 8 and 18
            then 'F1'
        when (
            extract(isodow from ts_rome) between 1 and 5
            and (hour_rome = 7 or hour_rome between 19 and 22)
        )
          or (
            extract(isodow from ts_rome) = 6
            and hour_rome between 7 and 22
        )
            then 'F2'
        else 'F3'
    end as time_band,
    case
        when extract(month from ts_rome) in (12, 1, 2) then 'Winter'
        when extract(month from ts_rome) in (3, 4, 5) then 'Spring'
        when extract(month from ts_rome) in (6, 7, 8) then 'Summer'
        else 'Autumn'
    end as season
from distinct_hours
