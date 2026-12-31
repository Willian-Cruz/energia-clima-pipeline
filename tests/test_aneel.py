from datetime import date
from decimal import Decimal

import httpx
import pytest

from energia_clima import aneel

HEADER = '"DatGeracaoConjuntoDados";"DatCompetencia";"NomBandeiraAcionada";"VlrAdicionalBandeira"\n'


def row(month="2025-08-01", flag="Vermelha P2", value="78,77"):
    return f'"2026-12-28";"{month}";"{flag}";"{value}"\n'


@pytest.mark.parametrize(
    "text, expected", [("78,77", "78.77"), (",00", "0"), ("1.234,56", "1234.56")]
)
def test_parse_brazilian_number(text, expected):
    [record] = aneel.parse(HEADER + row(value=text))
    assert (record.month, record.flag) == (date(2025, 8, 1), "Vermelha P2")
    assert record.surcharge_brl_mwh == Decimal(expected)


@pytest.mark.parametrize(
    "invalid", [{"flag": "Roxa"}, {"month": "2025-08-15"}, {"value": ""}, {"value": "-1,00"}]
)
def test_invalid_row_fails(invalid):
    with pytest.raises(ValueError):
        aneel.parse(HEADER + row(**invalid))


def test_changed_layout_fails():
    with pytest.raises(ValueError, match="colunas inesperadas"):
        aneel.parse("mes;bandeira\n2025-08-01;Verde\n")


def test_fetch_decodes_accents_and_bom():
    body = (HEADER + row(flag="Escassez Hídrica")).encode("utf-8-sig")
    transport = httpx.MockTransport(lambda request: httpx.Response(200, content=body))
    with httpx.Client(transport=transport) as client:
        [record] = aneel.fetch(client)
    assert record.flag == "Escassez Hídrica"
