-- Média das capitais de cada subsistema, com peso igual à população do estado.
-- Só entram dias com todas as capitais, para a média não mudar de composição.
with expected as (
    select subsystem, count(*) as cities
    from {{ ref('capitais') }}
    group by subsystem
)

select
    c.subsystem,
    w.date,
    count(*) as cities,
    round(sum(w.temperature_avg_c * c.population) / sum(c.population), 2) as temperature_avg_c,
    round(sum(w.temperature_max_c * c.population) / sum(c.population), 2) as temperature_max_c,
    round(sum(w.temperature_min_c * c.population) / sum(c.population), 2) as temperature_min_c,
    round(sum(w.relative_humidity_avg_pct * c.population) / sum(c.population), 1)
        as relative_humidity_avg_pct
from {{ ref('int_weather__daily') }} as w
inner join {{ ref('capitais') }} as c on w.city = c.city
inner join expected as e on c.subsystem = e.subsystem
group by c.subsystem, w.date, e.cities
having count(*) = e.cities
