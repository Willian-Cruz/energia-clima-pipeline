import csv
from pathlib import Path

from energia_clima.config import LOCATIONS

SEED = Path(__file__).resolve().parents[1] / "dbt" / "seeds" / "capitais.csv"


def test_collected_cities_match_the_dbt_weights():
    with SEED.open(encoding="utf-8") as file:
        weights = [(row["city"], row["subsystem"]) for row in csv.DictReader(file)]
    assert sorted(weights) == sorted((item.city, item.subsystem) for item in LOCATIONS)
