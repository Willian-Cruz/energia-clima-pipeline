"""Configurações do pipeline."""

import os
from dataclasses import dataclass

# Por padrão conecta pelo socket local, com o usuário do sistema (autenticação peer).
DATABASE_URL = os.getenv("DATABASE_URL", "dbname=energia_clima")

TIMEZONE = "America/Sao_Paulo"
HOURLY_VARIABLES = ("temperature_2m", "relative_humidity_2m")

# A API histórica publica os dados com alguns dias de atraso.
ARCHIVE_DELAY_DAYS = 6
LOOKBACK_DAYS = 30


@dataclass(frozen=True)
class Location:
    city: str
    subsystem: str  # subsistema do ONS que a cidade representa
    latitude: float
    longitude: float


# Uma cidade por subsistema: é uma aproximação, não a média climática da região.
LOCATIONS = (
    Location("sao_paulo", "SE", -23.55, -46.63),
    Location("porto_alegre", "S", -30.03, -51.23),
    Location("recife", "NE", -8.05, -34.88),
    Location("manaus", "N", -3.12, -60.02),
)
