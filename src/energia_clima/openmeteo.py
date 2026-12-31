"""Extração e validação dos dados da API histórica da Open-Meteo."""

import logging
from datetime import date

import httpx
from pydantic import BaseModel, model_validator

from energia_clima import http
from energia_clima.config import HOURLY_VARIABLES, TIMEZONE, Location

API_URL = "https://archive-api.open-meteo.com/v1/archive"

logger = logging.getLogger(__name__)


class Hourly(BaseModel):
    time: list[str]
    temperature_2m: list[float | None]
    relative_humidity_2m: list[float | None]

    @model_validator(mode="after")
    def same_length(self) -> "Hourly":
        if not len(self.time) == len(self.temperature_2m) == len(self.relative_humidity_2m):
            raise ValueError("séries horárias com tamanhos diferentes")
        return self


class ArchiveResponse(BaseModel):
    latitude: float
    longitude: float
    timezone: str
    hourly: Hourly


def fetch(client: httpx.Client, location: Location, start: date, end: date) -> ArchiveResponse:
    response = http.get(
        client,
        API_URL,
        params={
            "latitude": location.latitude,
            "longitude": location.longitude,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "hourly": ",".join(HOURLY_VARIABLES),
            "timezone": TIMEZONE,
        },
    )
    return ArchiveResponse.model_validate(response.json())


def split_by_day(data: ArchiveResponse) -> dict[date, dict]:
    """Agrupa a resposta por dia, descartando dias incompletos."""
    days: dict[date, dict] = {}
    hourly = data.hourly.model_dump()
    for index, timestamp in enumerate(hourly["time"]):
        day = date.fromisoformat(timestamp[:10])
        payload = days.setdefault(day, {name: [] for name in hourly})
        for name, values in hourly.items():
            payload[name].append(values[index])

    complete = {}
    for day, payload in days.items():
        missing = any(None in payload[name] for name in HOURLY_VARIABLES)
        if len(payload["time"]) != 24 or missing:
            logger.warning("dia %s incompleto, será buscado novamente", day)
            continue
        complete[day] = payload
    return complete
