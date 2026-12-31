CREATE SCHEMA IF NOT EXISTS raw;

-- Camada bruta: uma linha por cidade e dia, com a série horária em JSON.
CREATE TABLE IF NOT EXISTS raw.openmeteo_weather (
    city        text        NOT NULL,
    subsystem   text        NOT NULL,
    date        date        NOT NULL,
    payload     jsonb       NOT NULL,
    ingested_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (city, date)
);
