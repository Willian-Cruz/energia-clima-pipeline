select
    subsystem,
    date,
    load_mwmed
from {{ source('raw', 'ons_load') }}
