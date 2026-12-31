-- Falha se houver mais de uma linha por subsistema e dia.
select subsystem, date
from {{ ref('fct_energy_weather_daily') }}
group by subsystem, date
having count(*) > 1
