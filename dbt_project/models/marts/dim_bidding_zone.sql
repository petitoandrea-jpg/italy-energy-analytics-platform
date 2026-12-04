select
    'IT-North'::varchar(20) as bidding_zone,
    'Italy - North'::varchar(50) as zone_name,
    'IT'::varchar(2) as country_code,
    true as is_italian_zone,
    'Milan'::varchar(50) as reference_weather_city,
    'EUR'::varchar(3) as currency

union all

select
    'IT-South'::varchar(20) as bidding_zone,
    'Italy - South'::varchar(50) as zone_name,
    'IT'::varchar(2) as country_code,
    true as is_italian_zone,
    'Naples'::varchar(50) as reference_weather_city,
    'EUR'::varchar(3) as currency

union all

select
    'DE-LU'::varchar(20) as bidding_zone,
    'Germany / Luxembourg (Benchmark)'::varchar(50) as zone_name,
    'DE'::varchar(2) as country_code,
    false as is_italian_zone,
    null::varchar(50) as reference_weather_city,
    'EUR'::varchar(3) as currency
