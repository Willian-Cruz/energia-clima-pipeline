from datetime import date, timedelta

import httpx
import pytest

from energia_clima import openmeteo
from energia_clima.config import LOCATIONS
from energia_clima.pipeline import resume_date


def body(temperatures):
    hours = [f"2025-01-01T{h:02d}:00" for h in range(24)]
    return {
        "latitude": -23.5,
        "longitude": -46.6,
        "timezone": "America/Sao_Paulo",
        "hourly": {
            "time": hours,
            "temperature_2m": temperatures,
            "relative_humidity_2m": [70] * 24,
        },
    }


def fetch_with(handler):
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        return openmeteo.fetch(client, LOCATIONS[0], date(2025, 1, 1), date(2025, 1, 1))


def test_complete_day_is_kept():
    data = fetch_with(lambda request: httpx.Response(200, json=body([20.0] * 24)))
    assert list(openmeteo.split_by_day(data)) == [date(2025, 1, 1)]


def test_day_with_missing_value_is_discarded():
    data = fetch_with(lambda request: httpx.Response(200, json=body([20.0] * 23 + [None])))
    assert openmeteo.split_by_day(data) == {}


def test_client_error_is_not_retried():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(400)

    with pytest.raises(httpx.HTTPStatusError):
        fetch_with(handler)
    assert len(calls) == 1


END = date(2025, 3, 31)


def span(first, last):
    return {first + timedelta(days=i) for i in range((last - first).days + 1)}


def test_first_load_uses_lookback_window():
    assert resume_date(set(), END) == date(2025, 3, 2)


def test_up_to_date():
    assert resume_date(span(date(2025, 3, 2), END), END) is None


def test_gap_is_reloaded():
    loaded = span(date(2025, 3, 2), END) - {date(2025, 3, 10)}
    assert resume_date(loaded, END) == date(2025, 3, 10)


def test_long_pause_resumes_from_last_load():
    assert resume_date(span(date(2025, 1, 1), date(2025, 1, 5)), END) == date(2025, 1, 6)
