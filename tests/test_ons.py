from datetime import date
from decimal import Decimal

import pytest

from energia_clima import ons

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
