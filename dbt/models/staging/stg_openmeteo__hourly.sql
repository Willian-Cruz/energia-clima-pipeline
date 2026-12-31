-- Uma linha por cidade e hora, a partir das listas do JSON.
select
    w.subsystem,
    w.city,
    w.date,
    h.observed_at::timestamp as observed_at,
    h.temperature::numeric as temperature_c,
    h.humidity::numeric as relative_humidity_pct
from {{ source('raw', 'openmeteo_weather') }} as w
cross join lateral rows from (
    jsonb_array_elements_text(w.payload -> 'time'),
    jsonb_array_elements_text(w.payload -> 'temperature_2m'),
    jsonb_array_elements_text(w.payload -> 'relative_humidity_2m')
) as h (observed_at, temperature, humidity)
