from datetime import date
from decimal import Decimal

import httpx
import pytest

from energia_clima import ons, pipeline

HEADER = "id_subsistema;nom_subsistema;din_instante;val_cargaenergiamwmed\n"


def test_parse_row():
    [record] = ons.parse(HEADER + "SE;Sudeste/Centro-Oeste;2025-01-01;40463.79\n")
    assert (record.subsystem, record.date) == ("SE", date(2025, 1, 1))
    assert record.load_mwmed == Decimal("40463.79")


def test_row_without_value_is_skipped():
    assert ons.parse(HEADER + "N;Norte;2025-01-01;\n") == []


def test_changed_layout_fails():
    with pytest.raises(ValueError, match="colunas inesperadas"):
        ons.parse("subsistema;data;valor\nN;2025-01-01;1\n")


def test_unknown_subsystem_fails():
    with pytest.raises(ValueError):
        ons.parse(HEADER + "XX;Outro;2025-01-01;10\n")


def test_unpublished_current_year_is_only_a_warning(monkeypatch, caplog):
    def not_found(client, year):
        request = httpx.Request("GET", "https://exemplo.test")
        raise httpx.HTTPStatusError("404", request=request, response=httpx.Response(404))

    monkeypatch.setattr(ons, "fetch", not_found)
    today = date(2027, 1, 1)
    pipeline.run_load(None, None, today, None, today)
    assert "ainda não publicado" in caplog.text
    with pytest.raises(httpx.HTTPStatusError):
        pipeline.run_load(None, None, date(2020, 1, 1), date(2020, 12, 31), today)
