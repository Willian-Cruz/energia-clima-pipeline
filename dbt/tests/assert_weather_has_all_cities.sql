-- Avisa quando um dia fica fora da tabela final porque falta o clima de alguma capital.
{{ config(severity='warn') }}

select c.subsystem, d.date, count(*) as missing_cities
from (select distinct date from {{ ref('int_weather__daily') }}) as d
cross join {{ ref('capitais') }} as c
left join {{ ref('int_weather__daily') }} as w on w.city = c.city and w.date = d.date
where w.city is null
group by c.subsystem, d.date
