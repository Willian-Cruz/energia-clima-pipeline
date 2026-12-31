"""Fluxo diário no Prefect: coleta das fontes, dbt build e atualidade dos dados."""

import argparse
import logging
import subprocess
import sys
from pathlib import Path

from prefect import flow, get_run_logger, task
from prefect.schedules import Cron
from prefect.settings import PREFECT_API_URL

from energia_clima import pipeline
from energia_clima.config import TIMEZONE

DBT_DIR = Path(__file__).resolve().parents[2] / "dbt"
SOURCES = ("clima", "carga", "bandeira")

# Os logs da coleta vão para o Prefect (extra_loggers no pyproject.toml).
logging.getLogger("energia_clima").setLevel(logging.INFO)


class FlowError(Exception):
    """Pelo menos uma etapa falhou."""


# As requisições já têm retentativas curtas; estas cobrem uma fonte fora do ar por alguns minutos.
@task(task_run_name="coleta-{source}", retries=2, retry_delay_seconds=300)
def collect(source: str) -> None:
    pipeline.run(source)


@task(task_run_name="dbt-{name}")
def dbt(name: str, command: list[str]) -> None:
    executable = Path(sys.executable).with_name("dbt")
    result = subprocess.run(
        [executable, "--no-use-colors", *command, "--project-dir", DBT_DIR]
        + ["--profiles-dir", DBT_DIR],
        capture_output=True,
        text=True,
    )
    get_run_logger().info("%s", result.stdout + result.stderr)
    if result.returncode:
        raise FlowError(f"dbt {' '.join(command)} terminou com código {result.returncode}")


@flow(name="energia-clima")
def daily() -> None:
    # Uma etapa por vez, para poupar a máquina. Uma falha não impede as próximas:
    # o dbt roda com os dados disponíveis, e o fluxo termina como falho.
    states = {f"coleta de {source}": collect(source, return_state=True) for source in SOURCES}
    states["dbt build"] = dbt("build", ["build"], return_state=True)
    states["atualidade dos dados"] = dbt("freshness", ["source", "freshness"], return_state=True)

    failed = [name for name, state in states.items() if not state.is_completed()]
    if failed:
        raise FlowError(f"etapas com falha: {', '.join(failed)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Executa o fluxo completo uma vez.")
    parser.add_argument(
        "--agendar", action="store_true", help="mantém o processo ligado e executa todo dia às 8h"
    )
    if parser.parse_args().agendar:
        # Com o servidor temporário, o processo ficaria ligado sem nunca executar o fluxo.
        if not PREFECT_API_URL.value():
            parser.error("inicie `prefect server start` e defina PREFECT_API_URL para agendar")
        daily.serve(name="diario", schedule=Cron("0 8 * * *", timezone=TIMEZONE), limit=1)
        return
    if daily(return_state=True).is_failed():
        raise SystemExit(1)
