"""Testes do fluxo, com um servidor temporário do Prefect e sem chamar as fontes nem o dbt."""

from types import SimpleNamespace

import pytest
from prefect.testing.utilities import prefect_test_harness

from energia_clima import flow


@pytest.fixture(scope="module", autouse=True)
def prefect_server():
    with prefect_test_harness(server_startup_timeout=120):
        yield


@pytest.fixture
def run_flow(monkeypatch):
    """Executa o fluxo com a etapa indicada quebrada; devolve o estado e as etapas chamadas."""

    def run(broken=None):
        called = []

        def fake_collect(source):
            called.append(source)
            if source == broken:
                raise RuntimeError("fonte fora do ar")

        def fake_dbt(command, **kwargs):
            called.append(command[2])
            code = 1 if command[2] == broken else 0
            return SimpleNamespace(stdout="", stderr="", returncode=code)

        monkeypatch.setattr(flow, "collect", flow.collect.with_options(retries=0))
        monkeypatch.setattr(flow.pipeline, "run", fake_collect)
        monkeypatch.setattr(flow, "subprocess", SimpleNamespace(run=fake_dbt))
        return flow.daily(return_state=True), called

    return run


STEPS = ["clima", "carga", "bandeira", "build", "source"]


def test_all_steps_run_in_order(run_flow):
    state, called = run_flow()
    assert state.is_completed()
    assert called == STEPS


@pytest.mark.parametrize(
    "broken, name",
    [
        ("clima", "coleta de clima"),
        ("build", "dbt build"),
        ("source", "atualidade dos dados"),
    ],
)
def test_failure_does_not_stop_the_other_steps_but_fails_the_flow(run_flow, broken, name):
    state, called = run_flow(broken)
    assert state.is_failed()
    assert called == STEPS
    with pytest.raises(flow.FlowError, match=f"etapas com falha: {name}$"):
        state.result()


def test_schedule_without_a_server_is_refused(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["energia-clima-fluxo", "--agendar"])
    monkeypatch.setattr(flow, "PREFECT_API_URL", SimpleNamespace(value=lambda: None))
    with pytest.raises(SystemExit):
        flow.main()
    assert "prefect server start" in capsys.readouterr().err
