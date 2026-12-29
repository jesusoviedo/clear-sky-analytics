"""Flow de Prefect que sincroniza las fuentes con Airbyte y reconstruye los modelos de dbt."""

import os
import subprocess
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv
from prefect import flow, get_run_logger, serve, task
from prefect.schedules import Cron

load_dotenv()

PROYECTO_DBT = Path(__file__).parent.parent / "clear_sky_py"
AIRBYTE_URL = os.environ["AIRBYTE_URL"]
CONNECTIONS = {
    "neows": os.environ["AIRBYTE_CONN_NEOWS"],
    "open_meteo": os.environ["AIRBYTE_CONN_OPEN_METEO"],
}
SEGUNDOS_ENTRE_CONSULTAS = int(os.getenv("AIRBYTE_SEGUNDOS_ENTRE_CONSULTAS", "30"))
SEGUNDOS_MAXIMOS_DE_ESPERA = int(os.getenv("AIRBYTE_SEGUNDOS_MAXIMOS_DE_ESPERA", "900"))
SEGUNDOS_MAXIMOS_DE_DBT = int(os.getenv("DBT_SEGUNDOS_MAXIMOS", "600"))


def obtener_token():
    """Pide un token de acceso a la API de Airbyte.

    El token vence a los pocos minutos, por eso se pide uno nuevo en cada request.

    Returns:
        str: token para el header Authorization.

    Raises:
        httpx.HTTPStatusError: si Airbyte rechaza las credenciales o responde con error.
    """
    respuesta = httpx.post(
        f"{AIRBYTE_URL}/applications/token",
        json={
            "client_id": os.environ["AIRBYTE_CLIENT_ID"],
            "client_secret": os.environ["AIRBYTE_CLIENT_SECRET"],
            "grant_type": "client_credentials",
        },
    )
    respuesta.raise_for_status()
    return respuesta.json()["access_token"]


def fallo_al_conectar(tarea, corrida, estado):
    """Indica si una task falló porque no pudo conectarse con Airbyte.

    Sirve para reintentar el disparo del sync sin duplicarlo: con cualquier otro error, como un
    ReadTimeout, el pedido pudo haber llegado.

    Args:
        tarea (prefect.Task): task que falló.
        corrida (prefect.client.schemas.TaskRun): corrida de la task.
        estado (prefect.State): estado final de la corrida.

    Returns:
        bool: True si el pedido no llegó a Airbyte.
    """
    try:
        estado.result()
    except (httpx.ConnectError, httpx.ConnectTimeout):
        return True
    except Exception:
        return False


def fallo_http(tarea, corrida, estado):
    """Indica si una task falló por un error al hablar con la API de Airbyte.

    Args:
        tarea (prefect.Task): task que falló.
        corrida (prefect.client.schemas.TaskRun): corrida de la task.
        estado (prefect.State): estado final de la corrida.

    Returns:
        bool: True si falló la conexión o Airbyte respondió con error.
    """
    try:
        estado.result()
    except httpx.HTTPError:
        return True
    except Exception:
        return False


@task(retries=2, retry_delay_seconds=60, retry_condition_fn=fallo_al_conectar)
def disparar_sync(connection_id):
    """Dispara el sync de una connection de Airbyte.

    Args:
        connection_id (str): id de la connection a sincronizar.

    Returns:
        int: id del job que creó Airbyte.

    Raises:
        httpx.HTTPStatusError: si Airbyte responde con error.
    """
    respuesta = httpx.post(
        f"{AIRBYTE_URL}/jobs",
        headers={"Authorization": f"Bearer {obtener_token()}"},
        json={"connectionId": connection_id, "jobType": "sync"},
    )
    respuesta.raise_for_status()
    job_id = respuesta.json()["jobId"]
    get_run_logger().info("Sync disparado: job %s", job_id)
    return job_id


@task(retries=2, retry_delay_seconds=60, retry_condition_fn=fallo_http)
def esperar_sync(job_id):
    """Consulta un job de Airbyte hasta que termina.

    Los estados finales son succeeded, failed y cancelled. Con cualquier otro sigue esperando:
    incomplete, por ejemplo, indica que falló un intento y que Airbyte todavía puede reintentar.

    Args:
        job_id (int): id del job a esperar.

    Raises:
        httpx.HTTPStatusError: si Airbyte responde con error.
        RuntimeError: si el job termina en failed o cancelled.
        TimeoutError: si el job no termina en SEGUNDOS_MAXIMOS_DE_ESPERA.
    """
    logger = get_run_logger()
    inicio = time.monotonic()
    while True:
        respuesta = httpx.get(
            f"{AIRBYTE_URL}/jobs/{job_id}",
            headers={"Authorization": f"Bearer {obtener_token()}"},
        )
        respuesta.raise_for_status()
        status = respuesta.json()["status"]
        logger.info("Job %s: %s", job_id, status)

        if status == "succeeded":
            return
        if status in ("failed", "cancelled"):
            raise RuntimeError(f"El job {job_id} de Airbyte terminó en {status}")
        if time.monotonic() - inicio > SEGUNDOS_MAXIMOS_DE_ESPERA:
            raise TimeoutError(
                f"El job {job_id} de Airbyte no terminó en {SEGUNDOS_MAXIMOS_DE_ESPERA} segundos"
            )
        time.sleep(SEGUNDOS_ENTRE_CONSULTAS)


@task(retries=1, retry_delay_seconds=60)
def construir_dbt():
    """Corre dbt build: construye todos los modelos y ejecuta los tests.

    Raises:
        RuntimeError: si falla algún modelo o test.
        subprocess.TimeoutExpired: si dbt no termina en SEGUNDOS_MAXIMOS_DE_DBT.
    """
    resultado = subprocess.run(
        ["dbt", "build"],
        cwd=PROYECTO_DBT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=SEGUNDOS_MAXIMOS_DE_DBT,
    )
    get_run_logger().info(resultado.stdout)
    if resultado.returncode != 0:
        raise RuntimeError(f"dbt build terminó con código {resultado.returncode}")


@flow
def actualizar_fuente(fuente):
    """Actualiza una fuente: la sincroniza y, si el sync termina bien, corre dbt build.

    Args:
        fuente (str): clave de CONNECTIONS, "neows" u "open_meteo".

    Raises:
        KeyError: si la fuente no está en CONNECTIONS.
    """
    job_id = disparar_sync(CONNECTIONS[fuente])
    esperar_sync(job_id)
    construir_dbt()


if __name__ == "__main__":
    # limit=1: a las 07:00 coinciden los dos horarios y dos dbt build a la vez chocarían.
    serve(
        actualizar_fuente.to_deployment(
            name="open-meteo-cada-hora",
            parameters={"fuente": "open_meteo"},
            schedule=Cron("0 * * * *", timezone="UTC"),
        ),
        actualizar_fuente.to_deployment(
            name="neows-diario",
            parameters={"fuente": "neows"},
            schedule=Cron("0 7 * * *", timezone="America/Asuncion"),
        ),
        limit=1,
    )
