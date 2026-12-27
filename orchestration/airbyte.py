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
    """Pide un token de acceso. Vence a los pocos minutos: se pide uno por request."""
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
    """Dispara el sync de una connection y devuelve el id del job."""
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
    """Consulta el job hasta que termina. Falla si no termina en succeeded o si se agota el tiempo."""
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
    """Sincroniza una fuente ("neows" u "open_meteo") y espera a que termine."""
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
