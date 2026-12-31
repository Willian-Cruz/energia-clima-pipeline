select *
from {{ ref('fct_energy_weather_daily') }}
where load_mwmed <= 0
    or temperature_avg_c not between -10 and 45
    or relative_humidity_avg_pct not between 0 and 100
    or not (temperature_min_c <= temperature_avg_c and temperature_avg_c <= temperature_max_c)
