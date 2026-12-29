"""Prepara el entorno de los tests: variables falsas y sin llamadas HTTP ni comandos reales."""

import os
import subprocess

import httpx
import pytest

# pipeline.py lee estas variables al importarse y load_dotenv no pisa las que ya existen,
# así que los tests nunca usan las credenciales del .env
VARIABLES_FALSAS = {
    "MOTHERDUCK_TOKEN": "token-de-prueba",
    "AIRBYTE_URL": "http://airbyte.prueba/api/public/v1",
    "AIRBYTE_CLIENT_ID": "cliente-de-prueba",
    "AIRBYTE_CLIENT_SECRET": "secreto-de-prueba",
    "AIRBYTE_CONN_NEOWS": "conexion-neows",
    "AIRBYTE_CONN_OPEN_METEO": "conexion-open-meteo",
    "AIRBYTE_SEGUNDOS_ENTRE_CONSULTAS": "0",
    "AIRBYTE_SEGUNDOS_MAXIMOS_DE_ESPERA": "900",
    "DBT_SEGUNDOS_MAXIMOS": "600",
}
os.environ.update(VARIABLES_FALSAS)


def respuesta(codigo, cuerpo=None, url="http://airbyte.prueba"):
    """Arma una respuesta de httpx como las que devuelven las APIs.

    Args:
        codigo (int): código HTTP.
        cuerpo (dict | list): contenido JSON.
        url (str): URL del pedido.

    Returns:
        httpx.Response: respuesta lista para usar.
    """
    return httpx.Response(codigo, json=cuerpo, request=httpx.Request("GET", url))


@pytest.fixture(autouse=True)
def sin_red(monkeypatch):
    """Hace fallar las llamadas HTTP y los comandos que un test no haya simulado.

    Args:
        monkeypatch (pytest.MonkeyPatch): fixture de pytest.
    """

    def bloquear(*argumentos, **opciones):
        """Corta el test ante una llamada que debía estar simulada.

        Raises:
            AssertionError: siempre.
        """
        raise AssertionError(f"Llamada sin simular: {argumentos}")

    monkeypatch.setattr(httpx, "get", bloquear)
    monkeypatch.setattr(httpx, "post", bloquear)
    monkeypatch.setattr(subprocess, "run", bloquear)
