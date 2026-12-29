"""Levanta, verifica y baja los servicios locales que necesita el pipeline.

Se usa desde la raíz a través del Makefile: make verificar, make levantar y make bajar.
"""

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

RAIZ = Path(__file__).parent.parent
COMPOSE = RAIZ / "metabase" / "docker-compose.yml"
URL_METABASE = "http://localhost:3000"
CONTENEDOR_AIRBYTE = "airbyte-abctl-control-plane"
# El Makefile corre este script con uv run, así que prefect y dbt están junto a este Python
BINARIOS = Path(sys.executable).parent
VARIABLES_OBLIGATORIAS = (
    "MOTHERDUCK_TOKEN",
    "AIRBYTE_URL",
    "AIRBYTE_CLIENT_ID",
    "AIRBYTE_CLIENT_SECRET",
    "AIRBYTE_CONN_NEOWS",
    "AIRBYTE_CONN_OPEN_METEO",
)
DEPLOYMENTS = ("open-meteo-cada-hora", "neows-diario")
FUENTES_RAW = {
    "om_obtener_prediccion": ("Datos Open-Meteo", "make sync-open-meteo"),
    "neo_obtener_lista_asteroide": ("Datos NASA NeoWs", "make sync-neows"),
}


class Informe:
    """Muestra el resultado de cada chequeo y recuerda si alguno falló."""

    def __init__(self):
        """Empieza un informe sin fallos."""
        self.hubo_fallos = False

    def agregar(self, estado, nombre, detalle, arreglo=""):
        """Imprime el resultado de un chequeo.

        Args:
            estado (str): "ok", "falla", "aviso" u "omitido".
            nombre (str): qué se chequeó.
            detalle (str): qué se encontró.
            arreglo (str): cómo corregirlo, si hace falta.

        Returns:
            bool: True si el estado es "ok".
        """
        print(f"{f'[{estado}]':<10}{nombre:<24}{detalle}")
        if arreglo:
            print(f"{'':<10}-> {arreglo}")
        self.hubo_fallos = self.hubo_fallos or estado == "falla"
        return estado == "ok"


def ejecutar(*comando, segundos=120, **opciones):
    """Ejecuta un comando y devuelve su resultado, sin lanzar errores si falla.

    Args:
        *comando (str): programa y argumentos.
        segundos (int): tiempo máximo de ejecución.
        **opciones: argumentos extra para subprocess.run.

    Returns:
        subprocess.CompletedProcess: código de salida y salida combinada. El código es 127 si el
        programa no existe y 124 si supera el tiempo máximo.
    """
    try:
        return subprocess.run(
            comando,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=segundos,
            **opciones,
        )
    except FileNotFoundError:
        return subprocess.CompletedProcess(comando, 127, f"No se encontró {comando[0]}")
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(comando, 124, f"No terminó en {segundos} segundos")


def responde(url):
    """Indica si una URL responde sin error.

    Args:
        url (str): URL a consultar.

    Returns:
        bool: True si respondió con un código de éxito.
    """
    try:
        return httpx.get(url, timeout=5).is_success
    except (httpx.HTTPError, httpx.InvalidURL):
        return False


def url_prefect():
    """Devuelve la URL de la API de Prefect configurada en el perfil o en el entorno.

    Returns:
        str: URL de la API, o cadena vacía si no hay ninguna configurada.
    """
    from prefect.settings import PREFECT_API_URL

    return PREFECT_API_URL.value() or ""


def describir_error(error):
    """Resume un error al hablar con una API, sin incluir datos del pedido.

    Args:
        error (Exception): error capturado.

    Returns:
        str: código HTTP, si hubo respuesta, o nombre del error.
    """
    if isinstance(error, httpx.HTTPStatusError):
        return f"HTTP {error.response.status_code}"
    return type(error).__name__


def describir_duracion(segundos):
    """Escribe una duración en minutos u horas.

    Args:
        segundos (float): duración.

    Returns:
        str: por ejemplo "25 min" o "6 h".
    """
    if segundos < 3600:
        return f"{int(segundos // 60)} min"
    return f"{int(segundos // 3600)} h"


def borrar_pid_viejo():
    """Borra el PID de un servidor de Prefect que ya no existe.

    Si queda, por ejemplo tras reiniciar el equipo, server start se niega a arrancar y
    server stop podría detener otro proceso que ahora tenga ese número.
    """
    from prefect.settings import PREFECT_HOME

    archivo = Path(PREFECT_HOME.value()) / "server.pid"
    try:
        pid = int(archivo.read_text())
    except (FileNotFoundError, ValueError):
        return
    if "prefect" not in ejecutar("ps", "-p", str(pid), "-o", "args=").stdout:
        archivo.unlink(missing_ok=True)


def verificar_requisitos(informe):
    """Chequea que estén los programas necesarios y que Docker esté en marcha.

    Args:
        informe (Informe): informe donde anotar los resultados.

    Returns:
        bool: True si Docker está disponible.
    """
    if shutil.which("abctl"):
        informe.agregar("ok", "abctl", "instalado")
    else:
        informe.agregar(
            "falla", "abctl", "no está instalado", "Ver airbyte/README.md, «Instalar con abctl»"
        )

    if ejecutar("docker", "info", segundos=20).returncode == 0:
        return informe.agregar("ok", "Docker", "en marcha")
    return informe.agregar("falla", "Docker", "no responde", "Iniciar Docker")


def verificar_env(informe):
    """Chequea que exista el .env y que tenga las variables obligatorias.

    Solo muestra los nombres de las variables, nunca sus valores.

    Args:
        informe (Informe): informe donde anotar los resultados.

    Returns:
        set: nombres de las variables obligatorias que faltan.
    """
    faltan = {variable for variable in VARIABLES_OBLIGATORIAS if not os.getenv(variable)}
    if not faltan:
        informe.agregar("ok", ".env", "variables obligatorias completas")
        return faltan

    detalle = "faltan " if (RAIZ / ".env").exists() else "no existe; faltan "
    informe.agregar(
        "falla",
        ".env",
        detalle + ", ".join(sorted(faltan)),
        "Completar el .env a partir de .env.example",
    )
    return faltan


def verificar_airbyte(informe, faltan):
    """Chequea que Airbyte responda, que acepte las credenciales y que tenga las connections.

    No dispara ningún sync.

    Args:
        informe (Informe): informe donde anotar los resultados.
        faltan (set): variables obligatorias que faltan en el .env.
    """
    url = os.getenv("AIRBYTE_URL")
    if not url:
        informe.agregar("omitido", "Airbyte", "falta AIRBYTE_URL")
        return
    if not responde(f"{url}/health"):
        informe.agregar(
            "falla",
            "Airbyte",
            f"no responde en {url}",
            f"docker start {CONTENEDOR_AIRBYTE} (si no está instalado: abctl local install)",
        )
        informe.agregar("omitido", "Connections", "Airbyte no responde")
        return
    informe.agregar("ok", "Airbyte", url)

    if any(variable.startswith("AIRBYTE_") for variable in faltan):
        informe.agregar("omitido", "Connections", "faltan variables de Airbyte en el .env")
        return

    # Se importa acá porque pipeline.py falla al importarse si faltan variables
    try:
        from pipeline import CONNECTIONS, obtener_token
    except ValueError:
        informe.agregar(
            "falla",
            ".env",
            "un tiempo opcional no es un entero",
            "Revisar las variables _SEGUNDOS_ del .env",
        )
        return

    try:
        encabezados = {"Authorization": f"Bearer {obtener_token()}"}
    except (httpx.HTTPError, ValueError, KeyError) as error:
        informe.agregar(
            "falla",
            "Credenciales Airbyte",
            f"no se obtuvo el token ({describir_error(error)})",
            "Revisar AIRBYTE_URL, AIRBYTE_CLIENT_ID y AIRBYTE_CLIENT_SECRET",
        )
        return
    informe.agregar("ok", "Credenciales Airbyte", "token obtenido")

    for fuente, connection_id in CONNECTIONS.items():
        nombre = f"Connection {fuente}"
        arreglo = f"Revisar AIRBYTE_CONN_{fuente.upper()} y la connection en Airbyte"
        try:
            respuesta = httpx.get(f"{url}/connections/{connection_id}", headers=encabezados)
            respuesta.raise_for_status()
            datos = respuesta.json()
        except (httpx.HTTPError, ValueError) as error:
            detalle = f"no se pudo consultar ({describir_error(error)})"
            informe.agregar("falla", nombre, detalle, arreglo)
            continue

        estado = datos.get("status")
        horario = datos.get("schedule", {}).get("scheduleType")
        if estado == "active" and horario == "manual":
            informe.agregar("ok", nombre, "activa y en Manual")
        else:
            informe.agregar("falla", nombre, f"status {estado}, schedule {horario}", arreglo)


def verificar_prefect(informe):
    """Chequea el servidor de Prefect y que pipeline.py esté atendiendo los deployments.

    Args:
        informe (Informe): informe donde anotar los resultados.
    """
    url = url_prefect()
    if not url:
        informe.agregar(
            "falla",
            "Prefect",
            "PREFECT_API_URL sin configurar",
            "uv run prefect config set PREFECT_API_URL=http://127.0.0.1:4200/api",
        )
        informe.agregar("omitido", "Pipeline", "no hay servidor de Prefect")
        return
    if not responde(f"{url}/health"):
        informe.agregar("falla", "Prefect", f"no responde en {url}", "make levantar-prefect")
        informe.agregar("omitido", "Pipeline", "Prefect no responde")
        return
    informe.agregar("ok", "Prefect", url)

    try:
        respuesta = httpx.post(f"{url}/deployments/filter", json={})
        respuesta.raise_for_status()
        listos = {d["name"] for d in respuesta.json() if d["status"] == "READY"}
    except (httpx.HTTPError, ValueError) as error:
        detalle = f"no se pudieron leer los deployments ({describir_error(error)})"
        informe.agregar("falla", "Pipeline", detalle, "Revisar los logs del servidor de Prefect")
        return
    if listos.issuperset(DEPLOYMENTS):
        informe.agregar("ok", "Pipeline", "los dos deployments en READY")
    else:
        informe.agregar(
            "aviso", "Pipeline", "no está atendiendo los horarios", "make pipeline, en otra terminal"
        )


def verificar_metabase(informe):
    """Chequea que Metabase responda.

    Args:
        informe (Informe): informe donde anotar los resultados.
    """
    if responde(f"{URL_METABASE}/api/health"):
        informe.agregar("ok", "Metabase", URL_METABASE)
    else:
        informe.agregar(
            "falla", "Metabase", f"no responde en {URL_METABASE}", "make levantar-metabase"
        )


def verificar_motherduck(informe, faltan):
    """Chequea con dbt debug que el token permita conectarse a MotherDuck.

    Args:
        informe (Informe): informe donde anotar los resultados.
        faltan (set): variables obligatorias que faltan en el .env.

    Returns:
        bool: True si la conexión funciona.
    """
    if "MOTHERDUCK_TOKEN" in faltan:
        return informe.agregar("omitido", "MotherDuck", "falta MOTHERDUCK_TOKEN")

    resultado = ejecutar(str(BINARIOS / "dbt"), "debug", cwd=RAIZ / "clear_sky_py")
    if resultado.returncode == 0:
        return informe.agregar("ok", "MotherDuck", "dbt debug sin errores")
    return informe.agregar(
        "falla",
        "MotherDuck",
        "dbt debug falló",
        "Ver el detalle: cd clear_sky_py && uv run --env-file ../.env dbt debug",
    )


def verificar_frescura(informe):
    """Chequea que las fuentes crudas tengan cargas recientes, con dbt source freshness.

    Los límites de aviso y de falla son los que declara _sources.yml.

    Args:
        informe (Informe): informe donde anotar los resultados.
    """
    proyecto = RAIZ / "clear_sky_py"
    archivo = proyecto / "target" / "sources.json"
    # Sin borrarlo, un dbt que falle al arrancar dejaría leer el resultado anterior
    archivo.unlink(missing_ok=True)
    ejecutar(str(BINARIOS / "dbt"), "source", "freshness", cwd=proyecto)

    try:
        resultados = json.loads(archivo.read_text())["results"]
    except (FileNotFoundError, ValueError, KeyError):
        informe.agregar(
            "falla",
            "Frescura",
            "dbt source freshness no dio resultados",
            "Ver el detalle: make dbt-freshness",
        )
        return

    estados = {"pass": "ok", "warn": "aviso"}
    cargas = {r["unique_id"].split(".")[-1]: r for r in resultados}
    for tabla, (nombre, comando) in FUENTES_RAW.items():
        carga = cargas.get(tabla, {})
        estado = estados.get(carga.get("status", "").lower(), "falla")
        segundos = carga.get("max_loaded_at_time_ago_in_s")
        if segundos is None:
            detalle = "no se pudo saber cuándo fue la última carga"
        else:
            detalle = f"última carga hace {describir_duracion(segundos)}"
        informe.agregar(estado, nombre, detalle, "" if estado == "ok" else comando)


def verificar():
    """Corre todos los chequeos sin cambiar nada.

    Returns:
        int: 0 si ninguno falló y 1 en caso contrario.
    """
    informe = Informe()
    verificar_requisitos(informe)
    faltan = verificar_env(informe)
    verificar_airbyte(informe, faltan)
    verificar_prefect(informe)
    verificar_metabase(informe)
    if verificar_motherduck(informe, faltan):
        verificar_frescura(informe)
    else:
        informe.agregar("omitido", "Frescura", "no hay conexión a MotherDuck")
    return int(informe.hubo_fallos)


def servidor_disponible():
    """Indica si hay un servidor de Prefect respondiendo y, si no, explica cómo levantarlo.

    Returns:
        bool: True si el servidor responde.
    """
    url = url_prefect()
    if url and responde(f"{url}/health"):
        return True
    print("Prefect no responde: ejecutar antes make levantar-prefect.")
    return False


def sincronizar(*fuentes):
    """Sincroniza fuentes con Airbyte, sin correr dbt.

    Reutiliza las tasks de pipeline.py dentro de un flow, así quedan los reintentos y los logs.

    Args:
        *fuentes (str): claves de CONNECTIONS, "neows" u "open_meteo".

    Returns:
        int: 0 si los syncs terminaron bien y 1 en caso contrario.
    """
    if not servidor_disponible():
        return 1

    from prefect import flow

    from pipeline import CONNECTIONS, disparar_sync, esperar_sync

    @flow(name="sincronizar-fuentes")
    def sincronizar_fuentes():
        for fuente in fuentes:
            esperar_sync(disparar_sync(CONNECTIONS[fuente]))

    estado = sincronizar_fuentes(return_state=True)
    return int(not estado.is_completed())


def ejecutar_flujo(deployment):
    """Lanza un deployment del pipeline y sigue la corrida hasta que termina.

    Necesita que make pipeline esté corriendo, porque es el que ejecuta la corrida.

    Args:
        deployment (str): nombre del deployment.

    Returns:
        int: código de salida de prefect, o 1 si no hay quién ejecute la corrida.
    """
    if not servidor_disponible():
        return 1

    respuesta = httpx.post(f"{url_prefect()}/deployments/filter", json={})
    respuesta.raise_for_status()
    if not any(d["name"] == deployment and d["status"] == "READY" for d in respuesta.json()):
        print("Nadie atiende los deployments: ejecutar antes make pipeline, en otra terminal.")
        return 1

    return subprocess.run(
        [
            str(BINARIOS / "prefect"),
            "deployment",
            "run",
            f"actualizar-fuente/{deployment}",
            "--watch",
        ]
    ).returncode


def levantar_metabase():
    """Levanta Metabase y espera a que su healthcheck lo dé por sano.

    Returns:
        int: código de salida de docker compose.
    """
    print("Levantando Metabase (puede tardar uno o dos minutos)...")
    resultado = ejecutar(
        "docker", "compose", "-f", str(COMPOSE), "up", "-d", "--wait", segundos=600
    )
    if resultado.returncode != 0:
        print(resultado.stdout)
    return resultado.returncode


def levantar_prefect():
    """Levanta el servidor de Prefect en segundo plano, si no está ya respondiendo.

    Returns:
        int: 0 si el servidor quedó respondiendo y 1 en caso contrario.
    """
    url = url_prefect()
    if not url:
        print("Falta PREFECT_API_URL: ver orchestration/README.md, «Ejecución».")
        return 1
    if responde(f"{url}/health"):
        print(f"Prefect ya está respondiendo en {url}")
        return 0

    print("Levantando el servidor de Prefect...", flush=True)
    borrar_pid_viejo()
    # Sin captura de salida: el proceso en segundo plano heredaría la tubería y no terminaría
    resultado = subprocess.run(
        [str(BINARIOS / "prefect"), "server", "start", "--background"]
    )
    if resultado.returncode != 0:
        return 1
    for _ in range(60):
        if responde(f"{url}/health"):
            print(f"Prefect responde en {url}")
            return 0
        time.sleep(1)
    print("Prefect no respondió en 60 segundos.")
    return 1


def levantar():
    """Levanta Metabase y Prefect, y después verifica todo. Airbyte solo se comprueba.

    Returns:
        int: 0 si todo quedó en orden y 1 en caso contrario.
    """
    fallo_metabase = levantar_metabase()
    fallo_prefect = levantar_prefect()
    print()
    fallo_verificacion = verificar()
    return int(bool(fallo_metabase or fallo_prefect or fallo_verificacion))


def bajar():
    """Detiene Metabase y el servidor de Prefect en segundo plano, sin borrar datos.

    Airbyte no se toca, porque puede tener connections de otros proyectos.

    Returns:
        int: 0 si se detuvo todo y 1 en caso contrario.
    """
    metabase = ejecutar("docker", "compose", "-f", str(COMPOSE), "down")
    print(metabase.stdout.strip())

    borrar_pid_viejo()
    prefect = ejecutar(str(BINARIOS / "prefect"), "server", "stop")
    print(prefect.stdout.strip())
    url = url_prefect()
    if url and responde(f"{url}/health"):
        print(
            "Prefect sigue respondiendo: se inició a mano. Detenerlo con Ctrl+C en su terminal."
        )
        return 1

    print(f"Airbyte sigue en marcha. Para detenerlo: docker stop {CONTENEDOR_AIRBYTE}")
    return int(metabase.returncode != 0 or prefect.returncode != 0)


ACCIONES = {
    "verificar": verificar,
    "levantar": levantar,
    "levantar-metabase": levantar_metabase,
    "levantar-prefect": levantar_prefect,
    "bajar": bajar,
    "sync": lambda: sincronizar("open_meteo", "neows"),
    "sync-open-meteo": lambda: sincronizar("open_meteo"),
    "sync-neows": lambda: sincronizar("neows"),
    "flujo-open-meteo": lambda: ejecutar_flujo("open-meteo-cada-hora"),
    "flujo-neows": lambda: ejecutar_flujo("neows-diario"),
}


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ACCIONES:
        sys.exit(f"Uso: servicios.py [{' | '.join(ACCIONES)}]")
    load_dotenv(RAIZ / ".env")
    sys.exit(ACCIONES[sys.argv[1]]())
