select
    month,
    flag as tariff_flag,
    surcharge_brl_mwh as tariff_surcharge_brl_mwh
from {{ source('raw', 'aneel_tariff_flag') }}
