"""Acesso ao PostgreSQL."""

from datetime import date
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

from energia_clima.aneel import FlagRecord
from energia_clima.config import Location
from energia_clima.ons import LoadRecord

SQL_DIR = Path(__file__).resolve().parents[2] / "sql"

UPSERT = """
INSERT INTO raw.openmeteo_weather (city, subsystem, date, payload)
VALUES (%s, %s, %s, %s)
ON CONFLICT (city, date) DO UPDATE
SET subsystem = EXCLUDED.subsystem, payload = EXCLUDED.payload, ingested_at = now()
"""


# Só atualiza quando o ONS revisa o valor.
UPSERT_LOAD = """
INSERT INTO raw.ons_load AS t (subsystem, date, load_mwmed)
VALUES (%s, %s, %s)
ON CONFLICT (subsystem, date) DO UPDATE
SET load_mwmed = EXCLUDED.load_mwmed, ingested_at = now()
WHERE t.load_mwmed IS DISTINCT FROM EXCLUDED.load_mwmed
"""

# Só atualiza quando a ANEEL corrige a bandeira ou o valor.
UPSERT_FLAG = """
INSERT INTO raw.aneel_tariff_flag AS t (month, flag, surcharge_brl_mwh)
VALUES (%s, %s, %s)
ON CONFLICT (month) DO UPDATE
SET flag = EXCLUDED.flag, surcharge_brl_mwh = EXCLUDED.surcharge_brl_mwh, ingested_at = now()
WHERE (t.flag, t.surcharge_brl_mwh)
    IS DISTINCT FROM (EXCLUDED.flag, EXCLUDED.surcharge_brl_mwh)
"""


def create_tables(connection: psycopg.Connection) -> None:
    for script in sorted(SQL_DIR.glob("*.sql")):
        connection.execute(script.read_text(encoding="utf-8"))


def loaded_dates(connection: psycopg.Connection, city: str) -> set[date]:
    rows = connection.execute("SELECT date FROM raw.openmeteo_weather WHERE city = %s", (city,))
    return {row[0] for row in rows}


def upsert_days(connection: psycopg.Connection, location: Location, days: dict[date, dict]) -> None:
    with connection.cursor() as cursor:
        cursor.executemany(
            UPSERT,
            [(location.city, location.subsystem, day, Jsonb(p)) for day, p in days.items()],
        )


def upsert_load(connection: psycopg.Connection, records: list[LoadRecord]) -> int:
    """Grava os registros e retorna quantos são novos ou mudaram."""
    with connection.cursor() as cursor:
        cursor.executemany(UPSERT_LOAD, [(r.subsystem, r.date, r.load_mwmed) for r in records])
        return cursor.rowcount


def upsert_flags(connection: psycopg.Connection, records: list[FlagRecord]) -> int:
    """Grava as bandeiras e retorna quantas são novas ou mudaram."""
    with connection.cursor() as cursor:
        cursor.executemany(UPSERT_FLAG, [(r.month, r.flag, r.surcharge_brl_mwh) for r in records])
        return cursor.rowcount
