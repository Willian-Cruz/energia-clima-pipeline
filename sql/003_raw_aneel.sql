-- Bandeira tarifária por mês, válida para todo o Sistema Interligado Nacional.
CREATE TABLE IF NOT EXISTS raw.aneel_tariff_flag (
    month             date        NOT NULL PRIMARY KEY,
    flag              text        NOT NULL,
    surcharge_brl_mwh numeric     NOT NULL,
    ingested_at       timestamptz NOT NULL DEFAULT now()
);
