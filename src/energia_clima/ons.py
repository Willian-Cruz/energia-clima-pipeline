"""Extração e validação da carga de energia diária (ONS Dados Abertos)."""

import csv
import datetime as dt
import io
import logging
from decimal import Decimal

import httpx
from pydantic import BaseModel, Field

from energia_clima import http

CSV_URL = (
    "https://ons-aws-prod-opendata.s3.amazonaws.com/dataset/carga_energia_di/"
    "CARGA_ENERGIA_{year}.csv"
)

logger = logging.getLogger(__name__)


class LoadRecord(BaseModel):
    subsystem: str = Field(validation_alias="id_subsistema", pattern="^(N|NE|S|SE)$")
    date: dt.date = Field(validation_alias="din_instante")
    load_mwmed: Decimal = Field(validation_alias="val_cargaenergiamwmed", gt=0)


def parse(content: str) -> list[LoadRecord]:
    """Converte o CSV em registros. Linhas sem valor são ignoradas."""
    reader = csv.DictReader(io.StringIO(content), delimiter=";")
    expected = {"id_subsistema", "din_instante", "val_cargaenergiamwmed"}
    if not expected <= set(reader.fieldnames or []):
        raise ValueError(f"colunas inesperadas no CSV do ONS: {reader.fieldnames}")

    records = []
    for row in reader:
        if not row["val_cargaenergiamwmed"]:
            logger.warning("sem carga: %s em %s", row["id_subsistema"], row["din_instante"])
            continue
        records.append(LoadRecord.model_validate(row))
    return records


def fetch(client: httpx.Client, year: int) -> list[LoadRecord]:
    response = http.get(client, CSV_URL.format(year=year))
    return parse(response.content.decode("utf-8-sig"))
