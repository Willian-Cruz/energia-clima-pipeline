"""Testes com PostgreSQL real, em um banco separado."""

import os
from datetime import date, timedelta
from decimal import Decimal

import httpx
import psycopg
import pytest
from psycopg.conninfo import conninfo_to_dict

from energia_clima import database, pipeline
from energia_clima.config import LOCATIONS
from energia_clima.ons import LoadRecord

TEST_URL = os.getenv("TEST_DATABASE_URL", "dbname=energia_clima_teste")


@pytest.fixture
def db():
    # Proteção: estes testes apagam o schema raw.
    assert conninfo_to_dict(TEST_URL).get("dbname", "").endswith("_teste")
    try:
        connection = psycopg.connect(TEST_URL, autocommit=True)
    except psycopg.OperationalError:
        if "TEST_DATABASE_URL" in os.environ:
            raise
        pytest.skip("banco energia_clima_teste indisponível")
    with connection:
        connection.execute("DROP SCHEMA IF EXISTS raw CASCADE")
        database.create_tables(connection)
        yield connection


def record(value):
    return LoadRecord(id_subsistema="SE", din_instante="2025-01-01", val_cargaenergiamwmed=value)


def rows(db):
    return db.execute("SELECT load_mwmed, ingested_at FROM raw.ons_load").fetchall()


def test_load_upsert_is_idempotent_and_applies_revisions(db):
    assert database.upsert_load(db, [record("100")]) == 1
    first = rows(db)
    assert database.upsert_load(db, [record("100")]) == 0
    assert rows(db) == first
    assert database.upsert_load(db, [record("110")]) == 1
    [(value, ingested_at)] = rows(db)
    assert value == Decimal("110")
    assert ingested_at > first[0][1]


def weather_api(request):
    params = request.url.params
    first, last = date.fromisoformat(params["start_date"]), date.fromisoformat(params["end_date"])
    days = [first + timedelta(days=i) for i in range((last - first).days + 1)]
    times = [f"{day}T{hour:02d}:00" for day in days for hour in range(24)]
    hourly = {
        "time": times,
        "temperature_2m": [20.0] * len(times),
        "relative_humidity_2m": [70] * len(times),
    }
    body = {"latitude": 0, "longitude": 0, "timezone": "America/Sao_Paulo", "hourly": hourly}
    return httpx.Response(200, json=body)


def test_deleted_days_are_reloaded(db):
    start, end = date(2025, 1, 1), date(2025, 1, 10)
    with httpx.Client(transport=httpx.MockTransport(weather_api)) as client:
        pipeline.run_weather(db, client, start, end)
        db.execute("DELETE FROM raw.openmeteo_weather WHERE date IN ('2025-01-04', '2025-01-08')")
        pipeline.run_weather(db, client, None, end)
    for location in LOCATIONS:
        assert len(database.loaded_dates(db, location.city)) == 10


@pytest.mark.parametrize(
    "broken, working", [("run_weather", "run_load"), ("run_load", "run_weather")]
)
def test_one_source_failing_does_not_stop_the_other(db, monkeypatch, broken, working):
    called = []

    def fail(*args):
        raise httpx.ConnectError("fora do ar")

    monkeypatch.setattr(pipeline, "DATABASE_URL", TEST_URL)
    monkeypatch.setattr(pipeline, broken, fail)
    monkeypatch.setattr(pipeline, working, lambda *args: called.append(True))
    with pytest.raises(pipeline.PipelineError):
        pipeline.run()
    assert called == [True]
