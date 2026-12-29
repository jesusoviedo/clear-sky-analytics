"""Tests de los chequeos de servicios.py, con las respuestas simuladas."""

import json
import subprocess

import httpx
import pytest
from conftest import VARIABLES_FALSAS, respuesta
from prefect.settings import PREFECT_HOME, temporary_settings

import servicios


@pytest.fixture
def informe():
    """Informe vacío.

    Returns:
        servicios.Informe: informe sin fallos.
    """
    return servicios.Informe()


def test_el_env_incompleto_no_muestra_valores(monkeypatch, capsys, informe):
    """El .env incompleto no muestra valores."""
    monkeypatch.delenv("AIRBYTE_CONN_NEOWS")

    faltan = servicios.verificar_env(informe)

    salida = capsys.readouterr().out
    assert faltan == {"AIRBYTE_CONN_NEOWS"}
    assert informe.hubo_fallos
    assert "secreto-de-prueba" not in salida


def test_airbyte_apagado_omite_las_connections(monkeypatch, capsys, informe):
    """Airbyte apagado omite las connections."""
    monkeypatch.setattr(servicios, "responde", lambda url: False)

    servicios.verificar_airbyte(informe, set())

    salida = capsys.readouterr().out
    assert informe.hubo_fallos
    assert "[omitido] Connections" in salida


def simular_airbyte(monkeypatch, token, connection):
    """Simula las respuestas de Airbyte al pedir un token y al consultar una connection.

    Args:
        monkeypatch (pytest.MonkeyPatch): fixture de pytest.
        token (httpx.Response): respuesta al pedido del token.
        connection (httpx.Response): respuesta a la consulta de cada connection.
    """
    monkeypatch.setattr(servicios, "responde", lambda url: True)
    monkeypatch.setattr(httpx, "post", lambda *a, **k: token)
    monkeypatch.setattr(httpx, "get", lambda *a, **k: connection)


def connection(estado, horario):
    """Arma la respuesta de una connection.

    Args:
        estado (str): status de la connection.
        horario (str): tipo de schedule.

    Returns:
        httpx.Response: respuesta de la API.
    """
    return respuesta(200, {"status": estado, "schedule": {"scheduleType": horario}})


TOKEN = respuesta(200, {"access_token": "token"})


def test_las_credenciales_rechazadas_muestran_el_codigo(monkeypatch, capsys, informe):
    """Las credenciales rechazadas muestran el código."""
    simular_airbyte(monkeypatch, respuesta(401), None)

    servicios.verificar_airbyte(informe, set())

    salida = capsys.readouterr().out
    assert informe.hubo_fallos
    assert "HTTP 401" in salida
    assert "secreto-de-prueba" not in salida


@pytest.mark.parametrize(
    "respuesta_connection, falla",
    [
        (connection("active", "manual"), False),
        (connection("active", "cron"), True),
        (connection("inactive", "manual"), True),
        (respuesta(404), True),
    ],
)
def test_las_connections_tienen_que_estar_activas_y_en_manual(
    monkeypatch, capsys, informe, respuesta_connection, falla
):
    """Las connections tienen que estar activas y en Manual."""
    simular_airbyte(monkeypatch, TOKEN, respuesta_connection)

    servicios.verificar_airbyte(informe, set())

    salida = capsys.readouterr().out
    etiqueta = "[falla]" if falla else "[ok]"
    for fuente in ("neows", "open_meteo"):
        assert f"{etiqueta:<10}Connection {fuente}" in salida
    assert informe.hubo_fallos is falla


def test_el_pid_de_un_proceso_que_no_es_prefect_se_borra(tmp_path, monkeypatch):
    """El PID de un proceso que no es Prefect se borra."""
    monkeypatch.setattr(
        servicios, "ejecutar", lambda *c, **k: subprocess.CompletedProcess(c, 0, "python otro.py")
    )
    archivo = tmp_path / "server.pid"
    archivo.write_text("123")

    with temporary_settings({PREFECT_HOME: tmp_path}):
        servicios.borrar_pid_viejo()

    assert not archivo.exists()


def test_el_pid_de_un_servidor_de_prefect_se_conserva(tmp_path, monkeypatch):
    """El PID de un servidor de Prefect se conserva."""
    monkeypatch.setattr(
        servicios, "ejecutar", lambda *c, **k: subprocess.CompletedProcess(c, 0, "prefect server")
    )
    archivo = tmp_path / "server.pid"
    archivo.write_text("123")

    with temporary_settings({PREFECT_HOME: tmp_path}):
        servicios.borrar_pid_viejo()

    assert archivo.exists()


def simular_freshness(monkeypatch, tmp_path, estados):
    """Simula dbt source freshness escribiendo el sources.json que dejaría.

    Args:
        monkeypatch (pytest.MonkeyPatch): fixture de pytest.
        tmp_path (pathlib.Path): carpeta que hace de raíz del repositorio.
        estados (dict): status de cada tabla; vacío si dbt no deja resultados.
    """
    proyecto = tmp_path / "clear_sky_py"
    target = proyecto / "target"
    target.mkdir(parents=True)

    def dbt(*comando, **opciones):
        """Hace de dbt: solo acepta source freshness sobre el proyecto.

        Returns:
            subprocess.CompletedProcess: con código 1 si alguna fuente está en Error.
        """
        assert comando[1:] == ("source", "freshness")
        assert opciones["cwd"] == proyecto
        if estados:
            resultados = [
                {"unique_id": f"source.clear_sky_py.raw.{tabla}", "status": estado}
                | ({} if estado == "Runtime Error" else {"max_loaded_at_time_ago_in_s": 7200})
                for tabla, estado in estados.items()
            ]
            (target / "sources.json").write_text(json.dumps({"results": resultados}))
        return subprocess.CompletedProcess(comando, int("Error" in estados.values()), "")

    monkeypatch.setattr(servicios, "RAIZ", tmp_path)
    monkeypatch.setattr(servicios, "ejecutar", dbt)


@pytest.mark.parametrize(
    "estado, etiqueta, falla",
    [("Pass", "[ok]", False), ("Warn", "[aviso]", False), ("Error", "[falla]", True)],
)
def test_la_frescura_usa_el_estado_de_dbt(
    monkeypatch, tmp_path, capsys, informe, estado, etiqueta, falla
):
    """La frescura usa el estado de dbt."""
    simular_freshness(monkeypatch, tmp_path, dict.fromkeys(servicios.FUENTES_RAW, estado))

    servicios.verificar_frescura(informe)

    salida = capsys.readouterr().out
    assert salida.count(etiqueta) == 2
    assert "hace 2 h" in salida
    assert informe.hubo_fallos is falla


@pytest.mark.parametrize(
    "estados",
    [
        {"om_obtener_prediccion": "Pass"},
        {"om_obtener_prediccion": "Pass", "neo_obtener_lista_asteroide": "Runtime Error"},
    ],
)
def test_una_fuente_sin_dato_de_carga_es_una_falla(
    monkeypatch, tmp_path, capsys, informe, estados
):
    """Una fuente sin dato de carga es una falla."""
    simular_freshness(monkeypatch, tmp_path, estados)

    servicios.verificar_frescura(informe)

    salida = capsys.readouterr().out
    assert "no se pudo saber cuándo fue la última carga" in salida
    assert informe.hubo_fallos


@pytest.mark.parametrize("conecta", [True, False])
def test_la_frescura_solo_se_chequea_si_dbt_conecta(monkeypatch, capsys, conecta):
    """La frescura solo se chequea si dbt conecta."""
    for nombre in ("requisitos", "airbyte", "prefect", "metabase"):
        monkeypatch.setattr(servicios, f"verificar_{nombre}", lambda *a: None)
    monkeypatch.setattr(
        servicios,
        "ejecutar",
        lambda *c, **k: subprocess.CompletedProcess(c, 0 if conecta else 1, ""),
    )
    llamadas = []
    monkeypatch.setattr(servicios, "verificar_frescura", llamadas.append)

    codigo = servicios.verificar()

    assert len(llamadas) == int(conecta)
    assert codigo == int(not conecta)
    assert ("[omitido] Frescura" in capsys.readouterr().out) is not conecta


def test_la_frescura_sin_resultados_es_una_falla(monkeypatch, tmp_path, informe):
    """La frescura sin resultados es una falla."""
    simular_freshness(monkeypatch, tmp_path, {})
    viejo = tmp_path / "clear_sky_py" / "target" / "sources.json"
    viejo.write_text('{"results": []}')

    servicios.verificar_frescura(informe)

    assert informe.hubo_fallos
    assert not viejo.exists()


def test_las_variables_de_prueba_cubren_las_obligatorias():
    """Las variables de prueba cubren las obligatorias."""
    assert set(servicios.VARIABLES_OBLIGATORIAS) <= set(VARIABLES_FALSAS)
