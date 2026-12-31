"""Extração e validação das bandeiras tarifárias mensais (ANEEL Dados Abertos)."""

import csv
import datetime as dt
import io
from decimal import Decimal
from typing import Literal

import httpx
from pydantic import BaseModel, Field, field_validator

from energia_clima import http

# Link direto do arquivo: o robots.txt do portal não permite o uso de /api/.
CSV_URL = (
    "https://dadosabertos.aneel.gov.br/dataset/7f43a020-6dc5-44b8-80b4-d97eaa94436c/"
    "resource/0591b8f6-fe54-437b-b72b-1aa2efd46e42/download/bandeira-tarifaria-acionamento.csv"
)


class FlagRecord(BaseModel):
    month: dt.date = Field(validation_alias="DatCompetencia")
    flag: Literal["Verde", "Amarela", "Vermelha P1", "Vermelha P2", "Escassez Hídrica"] = Field(
        validation_alias="NomBandeiraAcionada"
    )
    surcharge_brl_mwh: Decimal = Field(validation_alias="VlrAdicionalBandeira", ge=0)

    @field_validator("month")
    @classmethod
    def first_day(cls, value: dt.date) -> dt.date:
        if value.day != 1:
            raise ValueError("a competência deve ser o primeiro dia do mês")
        return value

    @field_validator("surcharge_brl_mwh", mode="before")
    @classmethod
    def brazilian_number(cls, value: str) -> str:
        """Converte "1.234,56" em "1234.56". O zero vem da fonte como ",00"."""
        return value.replace(".", "").replace(",", ".")


def parse(content: str) -> list[FlagRecord]:
    """Converte o CSV em registros, um por mês."""
    reader = csv.DictReader(io.StringIO(content), delimiter=";")
    expected = {"DatCompetencia", "NomBandeiraAcionada", "VlrAdicionalBandeira"}
    if not expected <= set(reader.fieldnames or []):
        raise ValueError(f"colunas inesperadas no CSV da ANEEL: {reader.fieldnames}")
    return [FlagRecord.model_validate(row) for row in reader]


def fetch(client: httpx.Client) -> list[FlagRecord]:
    response = http.get(client, CSV_URL)
    return parse(response.content.decode("utf-8-sig"))
