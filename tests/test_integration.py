"""Testes com PostgreSQL real, em um banco separado."""

import os
from datetime import date, timedelta
from decimal import Decimal

import httpx
import psycopg
import pytest
from psycopg.conninfo import conninfo_to_dict

from energia_clima import database, pipeline
from energia_clima.aneel import FlagRecord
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


def flag(month="2025-05-01", name="Amarela", value="18,85"):
    return FlagRecord(DatCompetencia=month, NomBandeiraAcionada=name, VlrAdicionalBandeira=value)


def test_flag_upsert_is_idempotent_and_applies_revisions(db):
    assert database.upsert_flags(db, [flag()]) == 1
    assert database.upsert_flags(db, [flag()]) == 0
    assert database.upsert_flags(db, [flag(name="Vermelha P1", value="44,63")]) == 1
    saved = db.execute("SELECT flag, surcharge_brl_mwh FROM raw.aneel_tariff_flag").fetchall()
    assert saved == [("Vermelha P1", Decimal("44.63"))]


def test_flag_period_includes_the_month_of_the_start_date(db, monkeypatch):
    months = ["2025-04-01", "2025-05-01", "2025-06-01", "2025-07-01"]
    monkeypatch.setattr(pipeline.aneel, "fetch", lambda client: [flag(m) for m in months])
    pipeline.run_flags(db, None, date(2025, 5, 15), date(2025, 6, 10))
    saved = db.execute("SELECT month FROM raw.aneel_tariff_flag ORDER BY month").fetchall()
    assert saved == [(date(2025, 5, 1),), (date(2025, 6, 1),)]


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


COLLECTORS = ("run_weather", "run_load", "run_flags")


@pytest.mark.parametrize("broken", COLLECTORS)
def test_one_source_failing_does_not_stop_the_others(db, monkeypatch, broken):
    called = []

    def fail(*args):
        raise httpx.ConnectError("fora do ar")

    monkeypatch.setattr(pipeline, "DATABASE_URL", TEST_URL)
    for name in COLLECTORS:
        monkeypatch.setattr(pipeline, name, lambda *args, name=name: called.append(name))
    monkeypatch.setattr(pipeline, broken, fail)
    with pytest.raises(pipeline.PipelineError):
        pipeline.run()
    assert called == [name for name in COLLECTORS if name != broken]
