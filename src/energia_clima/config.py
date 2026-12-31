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


# A capital de cada estado atendido pelo subsistema. A divisão do ONS não é a do IBGE: o Maranhão
# fica no Norte; Acre e Rondônia, no Sudeste/Centro-Oeste. Roraima fica de fora porque só entrou no
# sistema interligado em setembro de 2025. Os pesos por população estão em dbt/seeds/capitais.csv.
LOCATIONS = (
    Location("sao_paulo", "SE", -23.55, -46.63),
    Location("belo_horizonte", "SE", -19.92, -43.94),
    Location("rio_de_janeiro", "SE", -22.91, -43.18),
    Location("goiania", "SE", -16.68, -49.25),
    Location("vitoria", "SE", -20.32, -40.34),
    Location("cuiaba", "SE", -15.6, -56.1),
    Location("brasilia", "SE", -15.78, -47.93),
    Location("campo_grande", "SE", -20.44, -54.65),
    Location("porto_velho", "SE", -8.76, -63.9),
    Location("rio_branco", "SE", -9.97, -67.81),
    Location("curitiba", "S", -25.43, -49.27),
    Location("porto_alegre", "S", -30.03, -51.23),
    Location("florianopolis", "S", -27.6, -48.55),
    Location("salvador", "NE", -12.98, -38.49),
    Location("recife", "NE", -8.05, -34.88),
    Location("fortaleza", "NE", -3.72, -38.54),
    Location("joao_pessoa", "NE", -7.12, -34.86),
    Location("natal", "NE", -5.79, -35.21),
    Location("teresina", "NE", -5.09, -42.8),
    Location("maceio", "NE", -9.67, -35.74),
    Location("aracaju", "NE", -10.91, -37.07),
    Location("belem", "N", -1.46, -48.5),
    Location("sao_luis", "N", -2.53, -44.3),
    Location("manaus", "N", -3.12, -60.02),
    Location("palmas", "N", -10.17, -48.33),
    Location("macapa", "N", 0.04, -51.07),
)
