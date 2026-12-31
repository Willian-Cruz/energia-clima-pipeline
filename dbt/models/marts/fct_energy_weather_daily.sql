-- Uma linha por subsistema e dia, só para datas com carga e clima.
select
    l.subsystem,
    l.date,
    w.cities as weather_cities,
    l.load_mwmed,
    w.temperature_avg_c,
    w.temperature_max_c,
    w.temperature_min_c,
    w.relative_humidity_avg_pct,
    extract(isodow from l.date)::int as day_of_week,
    extract(isodow from l.date) in (6, 7) as is_weekend,
    f.name as holiday_name,
    f.type as holiday_type,
    extract(isodow from l.date) < 6 and f.date is null as is_business_day,
    b.tariff_flag,
    b.tariff_surcharge_brl_mwh
from {{ ref('stg_ons__load') }} as l
inner join {{ ref('int_weather__subsystem_daily') }} as w
    on l.subsystem = w.subsystem and l.date = w.date
left join {{ ref('feriados') }} as f
    on l.date = f.date
left join {{ ref('stg_aneel__tariff_flag') }} as b
    on date_trunc('month', l.date)::date = b.month
