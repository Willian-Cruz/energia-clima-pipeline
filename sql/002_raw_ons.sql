-- Carga de energia diária por subsistema, em MW médios.
CREATE TABLE IF NOT EXISTS raw.ons_load (
    subsystem   text        NOT NULL,
    date        date        NOT NULL,
    load_mwmed  numeric     NOT NULL,
    ingested_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (subsystem, date)
);
