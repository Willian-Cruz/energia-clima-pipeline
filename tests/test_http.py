import httpx
import pytest

from energia_clima import http


@pytest.fixture(autouse=True)
def no_wait(monkeypatch):
    monkeypatch.setattr(http.get.retry, "sleep", lambda seconds: None)


def client_with(*outcomes):
    """Cliente que devolve um resultado por chamada; o último se repete."""
    calls = []

    def handler(request):
        outcome = outcomes[min(len(calls), len(outcomes) - 1)]
        calls.append(request)
        if outcome == "queda":
            raise httpx.ConnectError("sem rede", request=request)
        return httpx.Response(outcome)

    return httpx.Client(transport=httpx.MockTransport(handler)), calls


@pytest.mark.parametrize("failure", [429, 500, 503, "queda"])
def test_temporary_failure_is_retried(failure):
    client, calls = client_with(failure, 200)
    assert http.get(client, "https://exemplo.test").status_code == 200
    assert len(calls) == 2


def test_gives_up_after_five_attempts():
    client, calls = client_with(500)
    with pytest.raises(httpx.HTTPStatusError):
        http.get(client, "https://exemplo.test")
    assert len(calls) == 5
