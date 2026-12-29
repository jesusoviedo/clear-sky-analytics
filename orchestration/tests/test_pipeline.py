"""Tests de los reintentos y de la espera de los syncs de pipeline.py."""

import logging

import httpx
import pytest
from conftest import respuesta

import pipeline


class Estado:
    """Imita el estado de una task que terminó con error."""

    def __init__(self, error):
        """Guarda el error.

        Args:
            error (Exception): error que lanzó la task.
        """
        self.error = error

    def result(self):
        """Vuelve a lanzar el error, como hace Prefect.

        Raises:
            Exception: el error guardado.
        """
        raise self.error


def error_http(codigo):
    """Arma el error que lanza raise_for_status.

    Args:
        codigo (int): código HTTP.

    Returns:
        httpx.HTTPStatusError: error con esa respuesta.
    """
    r = respuesta(codigo)
    return httpx.HTTPStatusError("error", request=r.request, response=r)


@pytest.mark.parametrize(
    "error, reintenta",
    [
        (httpx.ConnectError("apagado"), True),
        (httpx.ConnectTimeout("lento"), True),
        (httpx.ReadTimeout("el pedido pudo haber llegado"), False),
        (error_http(500), False),
        (RuntimeError("otro"), False),
    ],
)
def test_el_disparo_solo_se_reintenta_si_no_llego(error, reintenta):
    """El disparo solo se reintenta si no llegó."""
    assert bool(pipeline.fallo_al_conectar(None, None, Estado(error))) is reintenta


@pytest.mark.parametrize(
    "error, reintenta",
    [
        (httpx.ConnectError("apagado"), True),
        (httpx.ReadTimeout("lento"), True),
        (error_http(500), True),
        (RuntimeError("el job terminó en failed"), False),
        (TimeoutError("no terminó"), False),
    ],
)
def test_la_espera_solo_se_reintenta_ante_errores_http(error, reintenta):
    """La espera solo se reintenta ante errores HTTP."""
    assert bool(pipeline.fallo_http(None, None, Estado(error))) is reintenta


@pytest.mark.parametrize(
    "task, reintentos, condicion",
    [
        (pipeline.disparar_sync, 2, pipeline.fallo_al_conectar),
        (pipeline.esperar_sync, 2, pipeline.fallo_http),
        (pipeline.construir_dbt, 1, None),
    ],
)
def test_cada_task_reintenta_con_su_condicion(task, reintentos, condicion):
    """Cada task reintenta con su condición."""
    assert task.retries == reintentos
    assert task.retry_condition_fn is condicion


@pytest.fixture
def airbyte(monkeypatch):
    """Simula un job de Airbyte que pasa por los estados indicados.

    Args:
        monkeypatch (pytest.MonkeyPatch): fixture de pytest.

    Returns:
        callable: recibe los estados y devuelve la lista de los que faltan consultar.
    """
    monkeypatch.setattr(pipeline, "obtener_token", lambda: "token")
    monkeypatch.setattr(pipeline, "get_run_logger", lambda: logging.getLogger("prueba"))

    def preparar(*estados):
        """Deja programados los estados que devolverá Airbyte."""
        pendientes = list(estados)
        monkeypatch.setattr(
            httpx, "get", lambda *a, **k: respuesta(200, {"status": pendientes.pop(0)})
        )
        return pendientes

    return preparar


def test_la_espera_termina_con_succeeded(airbyte):
    """La espera termina con succeeded."""
    pendientes = airbyte("running", "incomplete", "succeeded")

    pipeline.esperar_sync.fn(1)

    assert pendientes == []


@pytest.mark.parametrize("final", ["failed", "cancelled"])
def test_la_espera_falla_si_el_job_no_termina_bien(airbyte, final):
    """La espera falla si el job no termina bien."""
    airbyte("running", final)

    with pytest.raises(RuntimeError, match=final):
        pipeline.esperar_sync.fn(1)


def test_la_espera_tiene_un_tiempo_maximo(airbyte, monkeypatch):
    """La espera tiene un tiempo máximo."""
    airbyte("running")
    monkeypatch.setattr(pipeline, "SEGUNDOS_MAXIMOS_DE_ESPERA", -1)

    with pytest.raises(TimeoutError):
        pipeline.esperar_sync.fn(1)
