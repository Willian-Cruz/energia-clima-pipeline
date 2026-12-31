-- Dados sintéticos para a CI executar o dbt sem chamar as fontes. Execute na raiz do projeto.
INSERT INTO raw.ons_load (subsystem, date, load_mwmed)
SELECT s, d::date, 1000
FROM unnest(ARRAY['N', 'NE', 'S', 'SE']) AS s,
     generate_series(date '2025-01-01', date '2025-01-10', interval '1 day') AS d;

CREATE TEMP TABLE capitais (city text, state text, subsystem text, population bigint);
\copy capitais FROM 'dbt/seeds/capitais.csv' WITH (FORMAT csv, HEADER)

INSERT INTO raw.openmeteo_weather (city, subsystem, date, payload)
SELECT city, subsystem, d::date,
       jsonb_build_object(
           'time', (SELECT jsonb_agg(to_char(d + make_interval(hours => h), 'YYYY-MM-DD"T"HH24:MI'))
                    FROM generate_series(0, 23) AS h),
           'temperature_2m', (SELECT jsonb_agg(20) FROM generate_series(1, 24)),
           'relative_humidity_2m', (SELECT jsonb_agg(70) FROM generate_series(1, 24)))
FROM capitais,
     generate_series(timestamp '2025-01-01', timestamp '2025-01-10', interval '1 day') AS d;

INSERT INTO raw.aneel_tariff_flag (month, flag, surcharge_brl_mwh)
VALUES ('2025-01-01', 'Verde', 0);
