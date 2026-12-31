-- Falha quando há dados de um ano que ainda não está no seed de feriados.
select distinct extract(year from date) as year
from {{ ref('stg_ons__load') }}
where extract(year from date) not in (
    select extract(year from date) from {{ ref('feriados') }}
)
