# Orquestación con Prefect

Acá se programa el pipeline. [pipeline.py](pipeline.py) sincroniza cada fuente con Airbyte y después corre dbt, así los marts quedan al día con cada carga. El caso de uso y el recorrido completo de los datos están en el [README principal](../README.md).

## Qué hace el flow

`actualizar_fuente` recibe una fuente (`neows` u `open_meteo`) y ejecuta tres tasks, una después de la otra:

1. **`disparar_sync`** pide el sync por la API de Airbyte y obtiene el id del job.
2. **`esperar_sync`** consulta ese job hasta que termina, por defecto cada 30 segundos. Si queda en `incomplete`, sigue esperando: falló un intento, pero Airbyte todavía puede reintentar.
3. **`construir_dbt`** corre `dbt build` sobre [clear_sky_py](../clear_sky_py/README.md): todos los modelos y todos los tests. La salida queda en los logs de Prefect.

```mermaid
flowchart TD
    horario(["Horario del deployment"]) --> disparar["disparar_sync<br/>hasta 2 reintentos"]
    disparar --> esperar["esperar_sync<br/>consulta el job hasta que termina<br/>hasta 2 reintentos"]
    esperar -- "succeeded" --> construir["construir_dbt<br/>dbt build<br/>hasta 1 reintento"]
    esperar -- "failed, cancelled o tiempo agotado" --> falla["Corrida fallida<br/>dbt no corre"]
    construir -- "todo pasa" --> ok(["Completed"])
    construir -- "falla un modelo o un test" --> error["Corrida fallida"]

    classDef tarea fill:#1d2d63,stroke:#8fa3da,color:#ffffff
    classDef exito fill:#ffcf87,stroke:#b8863f,color:#10204a
    classDef fallo fill:#7a1f2b,stroke:#e08a94,color:#ffffff
    class disparar,esperar,construir tarea
    class ok exito
    class falla,error fallo
```

### Reintentos

Cada task se reintenta según cómo puede fallar, con una pausa de 60 segundos:

| Task | Reintentos | Cuándo |
|---|---|---|
| `disparar_sync` | 2 | Solo si no pudo conectarse con Airbyte. Así el pedido no llegó y el sync no se duplica |
| `esperar_sync` | 2 | Ante un error HTTP. Vuelve a consultar el mismo job |
| `construir_dbt` | 1 | Ante cualquier fallo, por ejemplo un corte momentáneo con MotherDuck. Reconstruir las tablas no duplica datos |

## Horarios

Cada fuente tiene su deployment, porque sus datos cambian a ritmos distintos:

| Deployment | Fuente | Horario |
|---|---|---|
| `open-meteo-cada-hora` | Open-Meteo | Cada hora (UTC) |
| `neows-diario` | NASA NeoWs | Todos los días, 07:00 de Paraguay |

Las corridas van de a una (`limit=1`). A las 07:00 coinciden los dos horarios, y así nunca hay dos `dbt build` a la vez sobre las mismas tablas.

## Configuración

Las variables se leen del `.env` de la raíz, que se crea a partir de [.env.example](../.env.example):

| Variable | Para qué sirve | Predeterminado |
|---|---|---|
| `AIRBYTE_URL` | URL de la API de Airbyte | Obligatoria |
| `AIRBYTE_CLIENT_ID`, `AIRBYTE_CLIENT_SECRET` | Credenciales de una Application de Airbyte | Obligatorias |
| `AIRBYTE_CONN_OPEN_METEO`, `AIRBYTE_CONN_NEOWS` | Id de cada connection | Obligatorias |
| `MOTHERDUCK_TOKEN` | Conexión de dbt a MotherDuck | Obligatoria |
| `AIRBYTE_SEGUNDOS_ENTRE_CONSULTAS` | Pausa entre consultas al job | 30 |
| `AIRBYTE_SEGUNDOS_MAXIMOS_DE_ESPERA` | Tiempo máximo de un sync | 900 (15 minutos) |
| `DBT_SEGUNDOS_MAXIMOS` | Tiempo máximo de `dbt build` | 600 (10 minutos) |

Los tiempos van en segundos enteros.

Así se ve el `.env` completo, con los secretos y los ids tapados:

![Archivo .env con todas las variables y los valores sensibles tapados](../docs/img/t7_env.png)

El client ID y el client secret salen de la página *Applications* de Airbyte, dentro de la cuenta del usuario:

![Página Applications de Airbyte, con el client ID tapado y el secret oculto](../docs/img/t7_airbyte_application.png)

En Airbyte, las dos connections tienen que estar en modo *Manual*, sin su propio cron. Si no, cada fuente se sincroniza dos veces. Así se ven NASA NeoWs y Open-Meteo; las otras dos connections no son de este proyecto:

![Connections de Airbyte, con NASA NeoWs y Open-Meteo en Manual](../docs/img/t7_airbyte_connections_manual.png)

## Ejecución

Antes de la primera vez hay que instalar las dependencias y los paquetes de dbt, como indica la [puesta en marcha](../README.md#puesta-en-marcha), y tener Airbyte corriendo. Después, desde la raíz del repositorio y con el servidor y el script cada uno en su terminal:

```bash
# una sola vez
uv run prefect config set PREFECT_API_URL=http://127.0.0.1:4200/api
# servidor y UI en http://127.0.0.1:4200
uv run prefect server start
# atiende los dos horarios; Ctrl+C para detenerlo
uv run python orchestration/pipeline.py
```

Hay que lanzarlo con `uv run`: el script llama al comando `dbt`, y así usa el dbt v2 del proyecto.

El último comando no termina solo: el script llama a `serve()`, que tiene que quedar corriendo en una terminal para atender los horarios. Si se cierra esa terminal, se detiene el servidor de Prefect o se apaga el equipo, no se ejecuta ninguna corrida.

En la primera terminal queda el servidor. En la segunda, el script confirma que atiende los dos deployments y va mostrando los logs de cada corrida:

![Dos terminales: el servidor de Prefect y pipeline.py atendiendo los dos deployments](../docs/img/t7_prefect_serve.png)

Con el script activo, los dos deployments aparecen en la UI como `Ready`, cada uno con su horario:

![Deployments open-meteo-cada-hora y neows-diario activos en Prefect, con la actividad de cada uno](../docs/img/t7_prefect_deployments.png)

Para actualizar una fuente en el momento, con esos procesos activos:

```bash
uv run prefect deployment run 'actualizar-fuente/neows-diario'
```

## Levantar y verificar los servicios

[servicios.py](servicios.py) revisa todo lo que el pipeline necesita. Se usa desde la raíz con el [Makefile](../Makefile), que lista sus comandos con `make`:

| Comando | Qué hace |
|---|---|
| `make verificar` | Corre todos los chequeos, sin cambiar nada |
| `make levantar` | Levanta Metabase y Prefect, y después verifica |
| `make levantar-metabase`, `make levantar-prefect` | Levantan una sola pieza |
| `make pipeline` | Corre `pipeline.py`. Tiene que quedar en una terminal |
| `make bajar` | Detiene Metabase y Prefect, sin borrar datos |

Para probar cada parte del pipeline por separado:

| Comando | Qué hace | Necesita |
|---|---|---|
| `make sync` | Sincroniza las dos fuentes con Airbyte, sin dbt | Airbyte y el servidor de Prefect |
| `make sync-open-meteo`, `make sync-neows` | Sincroniza una sola fuente | Airbyte y el servidor de Prefect |
| `make dbt-run` | Construye los modelos, sin tests | MotherDuck |
| `make dbt-build` | Construye los modelos y corre los tests | MotherDuck |
| `make flujo-open-meteo`, `make flujo-neows` | Corre el flujo completo, sync y `dbt build`, y sigue la corrida | `make pipeline` en otra terminal |

Estos comandos trabajan sobre los datos reales: cada sync agrega filas en `raw` y dbt reconstruye los modelos. `make sync` y los de dbt no pasan por la cola del pipeline (`limit=1`), así que conviene no lanzarlos cuando empieza la hora.

Cada chequeo termina en `ok`, `falla`, `aviso` u `omitido` (depende de otro que falló), y los fallos indican cómo corregirlos. Si alguno falla, el comando termina con error. Las credenciales, los tokens y los ids del `.env` no se muestran.

| Chequeo | Qué revisa |
|---|---|
| Requisitos | `abctl` instalado y Docker en marcha |
| `.env` | Que estén las variables obligatorias |
| Airbyte | Que responda, acepte las credenciales y tenga las dos connections activas y en *Manual*. No dispara syncs |
| Prefect | `PREFECT_API_URL` configurada y el servidor respondiendo |
| Pipeline | Los dos deployments en `READY`. Si no, es un `aviso`: falta `make pipeline` |
| Metabase | Que responda en http://localhost:3000 |
| MotherDuck | Que `dbt debug` pueda conectarse |
| Frescura | Que cada fuente de `raw` tenga cargas recientes, con `dbt source freshness` |

Los límites de la frescura son los de [_sources.yml](../clear_sky_py/models/staging/_sources.yml):

| Fuente | `aviso` si la última carga tiene más de | `falla` si tiene más de |
|---|---|---|
| Open-Meteo | 6 horas | 48 horas |
| NASA NeoWs | 30 horas | 72 horas |

Antes de `make bajar` hay que detener `make pipeline` con Ctrl+C, para no cortar una corrida en curso.

`make levantar-prefect` deja el servidor en segundo plano, y `make bajar` solo puede detener un servidor iniciado así. Uno lanzado con `prefect server start` en una terminal se detiene con Ctrl+C.

El script no arranca ni detiene Airbyte, porque su instalación puede tener connections de otros proyectos; ver el [README de airbyte](../airbyte/README.md#instalar-con-abctl).

## Tests

Los tests de [tests/](tests/) prueban con pytest qué errores reintenta `pipeline.py`, cómo termina la espera de un sync y los chequeos de `servicios.py`. Las respuestas de Airbyte, Prefect y dbt se simulan, y [conftest.py](tests/conftest.py) reemplaza las variables del `.env` por valores falsos y corta las llamadas HTTP y los comandos que un test no simule, así que se pueden correr sin servicios levantados. Desde la raíz:

```bash
make test
```

## Una corrida completa

La corrida de Open-Meteo del 27 de diciembre de 2026 a las 14:00, lanzada por su horario, terminó en `Completed` en 1 minuto y 20 segundos. El gráfico muestra las tres tasks en orden: `construir_dbt` empieza recién cuando termina `esperar_sync`.

![Corrida completa del flow actualizar-fuente, con sus tres tasks](../docs/img/t7_prefect_flow_run.png)

Los logs de esa misma corrida terminan con el resumen de `dbt build`: 9 modelos y 55 tests, 64 de 64 con éxito.

![Final de los logs de la corrida, con el resumen de dbt build y el estado Completed](../docs/img/t7_prefect_logs_dbt.png)

## Corridas programadas

Las corridas del último día, del 27 al 28 de diciembre de 2026, terminaron todas en `Completed`. En amarillo se ven las próximas, que Prefect ya dejó programadas:

![Corridas del último día en Prefect, todas completas, y las próximas ya programadas](../docs/img/t7_prefect_runs.png)

El dashboard de Prefect las resume: 20 corridas en el día y 0 fallidas, antes de la [prueba de fallo](#si-algo-falla).

![Dashboard de Prefect con 20 corridas completas en el día y 0 fallidas](../docs/img/t7_prefect_dashboard.png)

Todas son de `actualizar-fuente`, el único flow de este proyecto, que tiene los dos deployments. El contador de la captura dice «2 Flows» porque el mismo servidor de Prefect también guarda un flow de otro proyecto:

![Flow actualizar-fuente en Prefect, con sus 2 deployments](../docs/img/t7_prefect_flows.png)

En el Timeline de Airbyte se ven los syncs que dispararon esas corridas. NeoWs tuvo el de las 07:00:

![Timeline de NASA NeoWs en Airbyte, con el sync de las 07:00 terminado con éxito](../docs/img/t7_airbyte_timeline_neows.png)

Open-Meteo tiene uno por hora. El de las 07:00 empezó a las 07:02 porque esperó a que terminara la corrida de NeoWs:

![Timeline de Open-Meteo en Airbyte, con un sync por hora, todos con éxito](../docs/img/t7_airbyte_timeline_open_meteo.png)

Airbyte los muestra como «manually started» porque los inicia Prefect por la API y no un horario propio de la connection.

## Si algo falla

Si los [reintentos](#reintentos) no alcanzan, la corrida queda como fallida en Prefect y las siguientes continúan en su horario.

| Qué pasó | Error en los logs | ¿Corre dbt? |
|---|---|---|
| Airbyte está apagado o no responde | `ConnectError`, `ConnectTimeout` o `ReadTimeout` | No |
| Airbyte rechaza el pedido o responde con error | `HTTPStatusError` | No |
| El sync termina en `failed` o `cancelled` | `RuntimeError` | No |
| El sync supera su tiempo máximo | `TimeoutError` | No. Airbyte puede terminarlo igual, y esos datos los toma el siguiente `dbt build` |
| Falla un modelo o un test | `RuntimeError`, con la salida de dbt | Sí, con errores |
| `dbt build` supera su tiempo máximo | `TimeoutExpired` | Se corta. El detalle queda en `clear_sky_py/logs/` |

Por ejemplo, para probarlo, el sync de Open-Meteo de las 09:00 del 28 de diciembre de 2026 se canceló desde Airbyte. `esperar_sync` falló con `RuntimeError: El job 295 de Airbyte terminó en cancelled` y `construir_dbt` no llegó a empezar, así que los marts quedaron como estaban:

![Corrida fallida en Prefect: disparar_sync completa, esperar_sync fallida y construir_dbt sin ejecutar](../docs/img/t7_prefect_run_fallido.png)
