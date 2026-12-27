"""Tasks de Prefect que disparan y esperan los syncs de Airbyte."""

import os
import time

import httpx
from dotenv import load_dotenv
from prefect import flow, get_run_logger, serve, task
from prefect.schedules import Cron

load_dotenv()

AIRBYTE_URL = os.environ["AIRBYTE_URL"]
CONNECTIONS = {
    "neows": os.environ["AIRBYTE_CONN_NEOWS"],
    "open_meteo": os.environ["AIRBYTE_CONN_OPEN_METEO"],
}
SEGUNDOS_ENTRE_CONSULTAS = int(os.getenv("AIRBYTE_SEGUNDOS_ENTRE_CONSULTAS", "30"))
SEGUNDOS_MAXIMOS_DE_ESPERA = int(os.getenv("AIRBYTE_SEGUNDOS_MAXIMOS_DE_ESPERA", "900"))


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


@task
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


@task(timeout_seconds=SEGUNDOS_MAXIMOS_DE_ESPERA)
def esperar_sync(job_id):
    """Consulta un job de Airbyte hasta que termina.

    Si se agota SEGUNDOS_MAXIMOS_DE_ESPERA, Prefect corta la task y la marca como fallida.

    Args:
        job_id (int): id del job a esperar.

    Raises:
        httpx.HTTPStatusError: si Airbyte responde con error.
        RuntimeError: si el job termina en un estado distinto de succeeded.
    """
    logger = get_run_logger()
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
        if status not in ("pending", "running"):
            raise RuntimeError(f"El job {job_id} de Airbyte terminó en {status}")
        time.sleep(SEGUNDOS_ENTRE_CONSULTAS)


@flow
def sincronizar_fuente(fuente):
    """Sincroniza una fuente y espera a que termine.

    Args:
        fuente (str): clave de CONNECTIONS, "neows" u "open_meteo".

    Raises:
        KeyError: si la fuente no está en CONNECTIONS.
    """
    job_id = disparar_sync(CONNECTIONS[fuente])
    esperar_sync(job_id)


if __name__ == "__main__":
    serve(
        sincronizar_fuente.to_deployment(
            name="open-meteo-cada-hora",
            parameters={"fuente": "open_meteo"},
            schedule=Cron("0 * * * *", timezone="UTC"),
        ),
        sincronizar_fuente.to_deployment(
            name="neows-diario",
            parameters={"fuente": "neows"},
            schedule=Cron("0 7 * * *", timezone="America/Asuncion"),
        ),
    )
