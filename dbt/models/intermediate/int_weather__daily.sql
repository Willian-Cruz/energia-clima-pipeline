select
    subsystem,
    city,
    date,
    count(*) as hours,
    round(avg(temperature_c), 2) as temperature_avg_c,
    max(temperature_c) as temperature_max_c,
    min(temperature_c) as temperature_min_c,
    round(avg(relative_humidity_pct), 1) as relative_humidity_avg_pct
from {{ ref('stg_openmeteo__hourly') }}
group by subsystem, city, date
