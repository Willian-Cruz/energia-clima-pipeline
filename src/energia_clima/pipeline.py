"""Coleta incremental das fontes para a camada raw."""

import argparse
import logging
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import httpx
import psycopg

from energia_clima import aneel, database, ons, openmeteo
from energia_clima.config import (
    ARCHIVE_DELAY_DAYS,
    DATABASE_URL,
    LOCATIONS,
    LOOKBACK_DAYS,
    TIMEZONE,
)

logger = logging.getLogger(__name__)


class PipelineError(Exception):
    """Pelo menos uma fonte falhou."""


def resume_date(loaded: set[date], end: date) -> date | None:
    """Primeira data que falta carregar, ou None se estiver tudo em dia."""
    window_start = end - timedelta(days=LOOKBACK_DAYS - 1)
    if not loaded:
        return window_start
    # Se ficou mais tempo que a janela sem rodar, continua de onde parou.
    start = min(window_start, max(loaded) + timedelta(days=1))
    # Não preenche datas anteriores à primeira carga.
    day = max(start, min(loaded))
    while day <= end:
        if day not in loaded:
            return day
        day += timedelta(days=1)
    return None


def run_weather(
    connection: psycopg.Connection, client: httpx.Client, start: date | None, end: date
) -> None:
    for location in LOCATIONS:
        first = start or resume_date(database.loaded_dates(connection, location.city), end)
        if first is None or first > end:
            logger.info("%s: nada a carregar", location.city)
            continue
        days = openmeteo.split_by_day(openmeteo.fetch(client, location, first, end))
        with connection.transaction():
            database.upsert_days(connection, location, days)
        logger.info("%s: %d dias gravados (%s a %s)", location.city, len(days), first, end)


def run_load(
    connection: psycopg.Connection,
    client: httpx.Client,
    start: date | None,
    end: date | None,
    today: date,
) -> None:
    # O ONS publica um arquivo por ano. Sem --start, relê os anos dos últimos dias.
    first_year = (start or today - timedelta(days=LOOKBACK_DAYS)).year
    for year in range(first_year, (end or today).year + 1):
        try:
            records = ons.fetch(client, year)
        except httpx.HTTPStatusError as error:
            # No começo de janeiro o arquivo do ano novo pode não existir ainda.
            if year == today.year and error.response.status_code in (403, 404):
                logger.warning("ONS: arquivo de %d ainda não publicado", year)
                continue
            raise
        records = [
            r for r in records if (not start or r.date >= start) and (not end or r.date <= end)
        ]
        with connection.transaction():
            changed = database.upsert_load(connection, records)
        logger.info(
            "ONS %d: %d registros lidos, %d novos ou revisados", year, len(records), changed
        )


def run_flags(
    connection: psycopg.Connection, client: httpx.Client, start: date | None, end: date | None
) -> None:
    # O arquivo é pequeno e traz todo o histórico, então é relido por inteiro.
    first_month = start.replace(day=1) if start else None
    records = [
        r
        for r in aneel.fetch(client)
        if (not first_month or r.month >= first_month) and (not end or r.month <= end)
    ]
    with connection.transaction():
        changed = database.upsert_flags(connection, records)
    logger.info("ANEEL: %d meses lidos, %d novos ou revisados", len(records), changed)


def run(source: str = "tudo", start: date | None = None, end: date | None = None) -> None:
    today = datetime.now(ZoneInfo(TIMEZONE)).date()

    with (
        psycopg.connect(DATABASE_URL, autocommit=True) as connection,
        httpx.Client(timeout=60) as client,
    ):
        database.create_tables(connection)
        collectors = {
            "clima": lambda: run_weather(
                connection, client, start, end or today - timedelta(days=ARCHIVE_DELAY_DAYS)
            ),
            "carga": lambda: run_load(connection, client, start, end, today),
            "bandeira": lambda: run_flags(connection, client, start, end),
        }
        # As fontes são independentes: a falha de uma não impede a coleta das outras.
        failed = []
        for name, collect in collectors.items():
            if source not in (name, "tudo"):
                continue
            try:
                collect()
            except Exception:
                logger.exception("falha na coleta de %s", name)
                failed.append(name)

    if failed:
        raise PipelineError(f"coleta com falha: {', '.join(failed)}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Coleta dados de clima, carga de energia e bandeiras tarifárias."
    )
    parser.add_argument(
        "source", nargs="?", choices=["clima", "carga", "bandeira", "tudo"], default="tudo"
    )
    parser.add_argument("--start", type=date.fromisoformat, help="AAAA-MM-DD (reprocessamento)")
    parser.add_argument("--end", type=date.fromisoformat, help="AAAA-MM-DD")
    args = parser.parse_args()
    if args.start and args.end and args.start > args.end:
        parser.error("--start deve ser anterior ou igual a --end")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    # O httpx registra cada URL em INFO; os logs do pipeline já resumem a coleta.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    try:
        run(args.source, args.start, args.end)
    except PipelineError as error:
        logger.error("%s", error)
        raise SystemExit(1) from error
