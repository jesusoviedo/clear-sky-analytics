# Cielo despejado para ver asteroides

![Cielo nocturno sobre una ciudad, con un asteroide cruzando entre nubes dispersas](docs/img/portada.svg)

Pipeline de datos que cruza el pronóstico del tiempo con los acercamientos de asteroides a la Tierra, para saber desde qué ciudad de Paraguay vale la pena mirar el cielo. Este repositorio acompaña las tareas 5, 6 y 7 del curso Introducción a la Integración de Datos de la Maestría en Inteligencia Artificial y Análisis de Datos (Facultad Politécnica, Universidad Nacional de Asunción).

## El caso de uso

La pregunta es simple: **¿va a estar despejado en una ciudad de Paraguay cuando pase un asteroide cerca de la Tierra?**

Para responderla hacen falta dos fuentes que no se conocen entre sí. **NASA NeoWs** dice qué asteroides se acercan a la Tierra, cuándo es el máximo acercamiento y a qué distancia y velocidad pasan, qué tamaño tienen y si son potencialmente peligrosos. **Open-Meteo** da el pronóstico hora por hora de temperatura, precipitación y nubosidad para Asunción y Encarnación. Ninguna sola alcanza: un acercamiento a mediodía o con el cielo cubierto no sirve para observar. El pipeline las deja unidas por la hora UTC y marca qué horas son de noche (de las 20:00 a las 05:59, hora local) y cuáles tienen el cielo despejado (nubosidad de hasta el 25 %). Con eso, [una consulta sobre los marts](clear_sky_py/analyses/acercamientos_observables.sql) filtra los acercamientos que se pueden observar.

## Cómo viaja el dato

![Flujo del dato: Airbyte trae Open-Meteo y NASA NeoWs al schema raw de MotherDuck; dbt lo transforma en staging, intermediate y marts y corre los tests; Metabase lee los marts. Prefect dispara primero el sync y después dbt build.](docs/img/flujo_datos.svg)

**Prefect** marca el ritmo: en el horario de cada fuente dispara su sincronización y, cuando termina bien, corre dbt. De traer los datos se encarga **Airbyte**, con dos [conectores propios](airbyte/README.md#fuentes) hechos en el Connector Builder. Open-Meteo se sincroniza cada hora, porque el pronóstico cambia durante el día, y NeoWs una vez por día a las 07:00 de Paraguay, con una ventana de hoy más 7 días. Las dos sincronizaciones usan Full Refresh | Append: cada corrida agrega filas en lugar de reemplazarlas, así que la base guarda la historia de cada pronóstico y de cada acercamiento.

| Fuente | Tabla en `raw` | Frecuencia |
|---|---|---|
| Open-Meteo (`/v1/forecast`) | `om_obtener_prediccion` | Cada hora (UTC) |
| NASA NeoWs (`/neo/rest/v1/feed`) | `neo_obtener_lista_asteroide` | Diaria, 07:00 de Paraguay |

Los datos crudos llegan a **MotherDuck**, a la base `clear_sky_py`, en el schema `raw`, con un prefijo por fuente (`om_`, `neo_`). A partir de ahí trabaja **dbt**, que escribe en sus propios schemas sin tocar los datos crudos. En **staging** desanida las listas que traen las APIs, castea los números que NeoWs manda como texto y renombra todo a español. En **intermediate** prepara dos piezas que el modelo necesita: las versiones de cada asteroide a medida que NASA corrige sus datos, y una serie continua de horas que cubre las dos fuentes. En **marts** arma un Star Schema (Kimball), con un hecho para el pronóstico, otro para los acercamientos y la dimensión de fechas que los une. Como se guardan todas las extracciones, la deduplicación (quedarse con la última por clave natural) se hace en las consultas.

Los schemas `staging` y `marts` equivalen a `main_staging` y `main_marts`, los nombres que dbt usaría por defecto y los que pide la tarea 7: la macro [generate_schema_name](clear_sky_py/macros/generate_schema_name.sql) les quita el prefijo `main_`.

## Recorrido por el repositorio

Esta sección sigue el pipeline de punta a punta y señala dónde se cumple cada punto de las tareas 5, 6 y 7. Si preferís los checklists, están al final, plegados: uno por cada tarea. Las tareas 3 (carga con Airbyte) y 4 (diseño del modelo) se entregaron como documentos aparte, que no están en el repositorio; donde se las menciona, el texto explica lo necesario.

**Extracción y carga: de las APIs a MotherDuck.** Los dos conectores de Airbyte están exportados como YAML: [open_meteo.yaml](airbyte/connectors/open_meteo.yaml) hace un pedido por ciudad y [nasa_neows.yaml](airbyte/connectors/nasa_neows.yaml) trae un registro por asteroide y quita los campos donde NASA repite la API key. Vienen de la tarea 3 y son el punto de partida de las tareas 5, 6 y 7 (T7.1). El [README de airbyte](airbyte/README.md) explica cómo instalar Airbyte, importar los conectores y crear el destino y las connections.

**dbt y sus fuentes.** El proyecto dbt vive en [clear_sky_py/](clear_sky_py/README.md) y corre con dbt v2. [dbt_project.yml](clear_sky_py/dbt_project.yml) define un schema y una materialización por capa, y [profiles.yml](clear_sky_py/profiles.yml) lo conecta a MotherDuck (T5.1). Las dos tablas crudas están declaradas en [_sources.yml](clear_sky_py/models/staging/_sources.yml), con sus tipos, descripciones, tests y freshness (T5.5).

**Staging: ordenar lo que llega.** Hay un modelo por fuente (T5.2). [stg_open_meteo__prediccion](clear_sky_py/models/staging/stg_open_meteo__prediccion.sql) convierte cada respuesta de 168 horas en una fila por ciudad, hora y extracción. [stg_nasa_neows__acercamiento_asteroide](clear_sky_py/models/staging/stg_nasa_neows__acercamiento_asteroide.sql) desanida cada acercamiento y castea las distancias y velocidades. El detalle está en el [README de staging](clear_sky_py/models/staging/README.md).

**Intermediate: preparar el modelo.** [int_asteroide_versiones](clear_sky_py/models/intermediate/int_asteroide_versiones.sql) abre una versión nueva de un asteroide cada vez que NASA cambia alguno de sus atributos: nombre, URL, diámetro, magnitud o marcas de peligro y Sentry (SCD tipo 2). [int_horas_utc](clear_sky_py/models/intermediate/int_horas_utc.sql) genera una hora por fila, sin huecos, para que ningún acercamiento quede sin su fecha (T5.3). El [README de intermediate](clear_sky_py/models/intermediate/README.md) explica por qué hacen falta.

**Marts: la estrella que responde la pregunta.** Tres dimensiones, [dim_fecha](clear_sky_py/models/marts/dim_fecha.sql), [dim_ciudad](clear_sky_py/models/marts/dim_ciudad.sql) y [dim_asteroide](clear_sky_py/models/marts/dim_asteroide.sql), y dos hechos, [fct_pronostico_por_ciudad](clear_sky_py/models/marts/fct_pronostico_por_ciudad.sql) y [fct_acercamiento_asteroide](clear_sky_py/models/marts/fct_acercamiento_asteroide.sql) (T5.4). Las reglas de negocio viven en un solo lugar: si es de noche está en `dim_fecha`, si el cielo está despejado está en el hecho del pronóstico, y el formato de la clave de fecha está en la macro [id_fecha](clear_sky_py/macros/id_fecha.sql). El [README de marts](clear_sky_py/models/marts/README.md) cuenta el diseño y sus limitaciones, y [acercamientos_observables.sql](clear_sky_py/analyses/acercamientos_observables.sql) es la consulta que responde la pregunta.

**Calidad: que nada se rompa en silencio.** `dbt build` corre 55 tests, y todos pasan ([salida completa](docs/dbt_build.txt)):
- **Genéricos (T6.2):** `unique`, `not_null`, `accepted_values` y `relationships`, en los `.yml` de cada capa. Controlan las claves, el dominio de las ciudades y las relaciones entre hechos y dimensiones.
- **dbt-expectations (T6.1 y T6.3):** el paquete se instala con [packages.yml](clear_sky_py/packages.yml), y sus cuatro tests en [_marts.yml](clear_sky_py/models/marts/_marts.yml) controlan rangos, tipos y que haya exactamente dos ciudades.
- **Singulares (T6.4):** ocho, en [clear_sky_py/tests/](clear_sky_py/tests/). Protegen lo que más importa: que la API key de NASA no quede guardada, que el SCD 2 no tenga versiones solapadas, que `dim_fecha` reproduzca los ejemplos del diseño y que ningún join pierda filas.

**Orquestación: que todo corra solo.** El flow de [pipeline.py](orchestration/pipeline.py) sincroniza una fuente con Airbyte, espera a que termine y corre `dbt build`, con un horario para cada fuente. Es la tarea 7 (T7.2 y T7.3), el paso que ya preveía el diseño de la tarea 4. El detalle está en el [README de orchestration](orchestration/README.md).

**Dashboard: ver la respuesta.** En Metabase, el dashboard «Observación de asteroides» lee los marts y muestra cuántos acercamientos se pueden observar, desde qué ciudad y en qué noches conviene salir, con filtros de noche y ciudad (T7.4 y T7.5). El SQL de cada visualización y las capturas están en el [README de metabase](metabase/README.md).

**Documentación: el mapa del pipeline.** Los nueve modelos y todas sus columnas están descritos en los `.yml` (T6.5). dbt docs dibuja con eso el DAG y el linaje de columnas. Las capturas están más abajo (T5.6 y T6.6).

<details>
<summary>Checklist de consignas de la tarea 5 (T5.1–T5.6)</summary>

| Consigna | Archivo |
|---|---|
| T5.1 | Proyecto dbt (v2): [dbt_project.yml](clear_sky_py/dbt_project.yml), [profiles.yml](clear_sky_py/profiles.yml) |
| T5.2 | [stg_open_meteo__prediccion.sql](clear_sky_py/models/staging/stg_open_meteo__prediccion.sql), [stg_nasa_neows__acercamiento_asteroide.sql](clear_sky_py/models/staging/stg_nasa_neows__acercamiento_asteroide.sql) |
| T5.3 | [int_asteroide_versiones.sql](clear_sky_py/models/intermediate/int_asteroide_versiones.sql), [int_horas_utc.sql](clear_sky_py/models/intermediate/int_horas_utc.sql) |
| T5.4 | Star Schema: [dim_ciudad.sql](clear_sky_py/models/marts/dim_ciudad.sql), [dim_fecha.sql](clear_sky_py/models/marts/dim_fecha.sql), [dim_asteroide.sql](clear_sky_py/models/marts/dim_asteroide.sql), [fct_pronostico_por_ciudad.sql](clear_sky_py/models/marts/fct_pronostico_por_ciudad.sql), [fct_acercamiento_asteroide.sql](clear_sky_py/models/marts/fct_acercamiento_asteroide.sql) |
| T5.5 | [_sources.yml](clear_sky_py/models/staging/_sources.yml) |
| T5.6 | [t5_6_dag_neows.png](docs/img/t5_6_dag_neows.png), [t5_6_dag_open_meteo.png](docs/img/t5_6_dag_open_meteo.png) (ver «Capturas») |
</details>

<details>
<summary>Checklist de consignas de la tarea 6 (T6.1–T6.6)</summary>

| Consigna | Archivo |
|---|---|
| T6.1 | [packages.yml](clear_sky_py/packages.yml) y [package-lock.yml](clear_sky_py/package-lock.yml) (`dbt_expectations` 0.10.10, instalado con `dbt deps`) |
| T6.2 | [_sources.yml](clear_sky_py/models/staging/_sources.yml), [_staging.yml](clear_sky_py/models/staging/_staging.yml), [_intermediate.yml](clear_sky_py/models/intermediate/_intermediate.yml), [_marts.yml](clear_sky_py/models/marts/_marts.yml) |
| T6.3 | 4 tests en [_marts.yml](clear_sky_py/models/marts/_marts.yml): `expect_table_row_count_to_equal` (`dim_ciudad`), `expect_column_values_to_be_between` (`dim_fecha.hora_utc` y `fct_pronostico_por_ciudad.nubosidad_pct`), `expect_column_values_to_be_of_type` (`dim_fecha.id_fecha`) |
| T6.4 | [assert_raw_neo_sin_api_key.sql](clear_sky_py/tests/assert_raw_neo_sin_api_key.sql), [assert_om_hourly_units_esperadas.sql](clear_sky_py/tests/assert_om_hourly_units_esperadas.sql), [assert_stg_om_168_horas_por_registro.sql](clear_sky_py/tests/assert_stg_om_168_horas_por_registro.sql), [assert_dim_fecha_tabla_3.sql](clear_sky_py/tests/assert_dim_fecha_tabla_3.sql), [assert_dim_fecha_sin_huecos.sql](clear_sky_py/tests/assert_dim_fecha_sin_huecos.sql), [assert_dim_asteroide_scd2_valido.sql](clear_sky_py/tests/assert_dim_asteroide_scd2_valido.sql), [assert_fct_acercamiento_sin_perdidas.sql](clear_sky_py/tests/assert_fct_acercamiento_sin_perdidas.sql), [assert_fct_pronostico_cielo_despejado.sql](clear_sky_py/tests/assert_fct_pronostico_cielo_despejado.sql) |
| T6.5 | [_sources.yml](clear_sky_py/models/staging/_sources.yml), [_staging.yml](clear_sky_py/models/staging/_staging.yml), [_intermediate.yml](clear_sky_py/models/intermediate/_intermediate.yml), [_marts.yml](clear_sky_py/models/marts/_marts.yml) |
| T6.6 | [t6_6_fct_acercamiento_general.png](docs/img/t6_6_fct_acercamiento_general.png), [t6_6_fct_acercamiento_columnas.png](docs/img/t6_6_fct_acercamiento_columnas.png) (ver «Capturas») |
| T6: todos los tests pasan | [docs/dbt_build.txt](docs/dbt_build.txt): 64 de 64 nodos con éxito |
</details>

<details>
<summary>Checklist de consignas de la tarea 7 (T7.1–T7.5)</summary>

| Consigna | Archivo |
|---|---|
| T7.1 | Airbyte: connections a MotherDuck funcionando. El enunciado pide MySQL como fuente; con el visto bueno del profesor, se usan las dos APIs de la tarea 3, Open-Meteo y NASA NeoWs. [README de airbyte](airbyte/README.md), [open_meteo.yaml](airbyte/connectors/open_meteo.yaml), [nasa_neows.yaml](airbyte/connectors/nasa_neows.yaml), [t7_airbyte_connections_manual.png](docs/img/t7_airbyte_connections_manual.png), [t7_airbyte_timeline_neows.png](docs/img/t7_airbyte_timeline_neows.png), [t7_airbyte_timeline_open_meteo.png](docs/img/t7_airbyte_timeline_open_meteo.png) |
| T7.2 | dbt: modelos en `main_staging` y `main_marts` ejecutándose. Acá son los schemas `staging` y `marts`, por la macro [generate_schema_name.sql](clear_sky_py/macros/generate_schema_name.sql); se mantuvieron así porque vienen del diseño de las tareas 4 a 6. [clear_sky_py/](clear_sky_py/README.md), [t7_prefect_logs_dbt.png](docs/img/t7_prefect_logs_dbt.png), [dbt_build.txt](docs/dbt_build.txt), [t7_motherduck_schemas.png](docs/img/t7_motherduck_schemas.png) (ver «Capturas») |
| T7.3 | Prefect: pipeline completo, con el `.env` configurado. [pipeline.py](orchestration/pipeline.py), [.env.example](.env.example), [README de orchestration](orchestration/README.md), [t7_env.png](docs/img/t7_env.png) |
| T7.4 | [Metabase](metabase/README.md): dashboard con 5 visualizaciones y 2 filtros. [docker-compose.yml](metabase/docker-compose.yml), [queries/](metabase/queries/README.md) |
| T7.5 | Capturas de Prefect con una ejecución exitosa: [t7_prefect_flow_run.png](docs/img/t7_prefect_flow_run.png), [t7_prefect_deployments.png](docs/img/t7_prefect_deployments.png), [t7_prefect_serve.png](docs/img/t7_prefect_serve.png), [t7_prefect_runs.png](docs/img/t7_prefect_runs.png), [t7_prefect_dashboard.png](docs/img/t7_prefect_dashboard.png) (dashboard de Prefect). Dashboard de Metabase: [t7_metabase_dashboard_1.png](docs/img/t7_metabase_dashboard_1.png), [t7_metabase_dashboard_2.png](docs/img/t7_metabase_dashboard_2.png), [t7_metabase_dashboard_3.png](docs/img/t7_metabase_dashboard_3.png), y con otros filtros, [t7_metabase_dashboard_filtros.pdf](docs/t7_metabase_dashboard_filtros.pdf) |
</details>

## Requisitos

- Python 3.14, fijado en `.python-version`.
- [uv](https://docs.astral.sh/uv/), que instala dbt v2 (`dbt~=2.0.20` en `pyproject.toml`) y Prefect.
- Una cuenta de MotherDuck con la base `clear_sky_py` y el schema `raw` cargado por Airbyte. Si todavía no hay datos, primero hay que seguir el [README de airbyte](airbyte/README.md).
- Para programar el pipeline: Airbyte corriendo en local, con las dos connections creadas y una [Application](airbyte/README.md#application-para-la-api) para usar su API.
- Para el dashboard: Docker en marcha y un token de MotherDuck.
- Opcional: `make`, para los [atajos que levantan y verifican los servicios](#levantar-y-verificar-los-servicios).

## Puesta en marcha

1. Clonar el repositorio y crear el archivo `.env` a partir de [.env.example](.env.example). Git lo ignora, así que no se sube. Para dbt alcanza con completar `MOTHERDUCK_TOKEN`; las variables `AIRBYTE_*` son para Prefect:

   ```bash
   git clone https://github.com/jesusoviedo/clear-sky-analytics.git
   cd clear-sky-analytics
   # crea el .env; después hay que completar los valores
   cp .env.example .env
   ```

2. Instalar las dependencias y construir los modelos:

   ```bash
   # instala Python 3.14, dbt v2 y Prefect según uv.lock
   uv sync
   cd clear_sky_py
   # instala los paquetes de dbt; Prefect también los necesita
   uv run --env-file ../.env dbt deps
   # construye los modelos y corre todos los tests
   uv run --env-file ../.env dbt build
   ```

   Los demás comandos, como verificar la conexión o la frescura de los datos, están en el [README de clear_sky_py](clear_sky_py/README.md#ejecución).

### Pipeline programado con Prefect

Prefect sincroniza cada fuente con Airbyte en su horario, Open-Meteo cada hora y NeoWs todos los días a las 07:00 de Paraguay, y después de cada sync corre `dbt build`. Desde la raíz, con el `.env` completo y un servidor de Prefect activo:

```bash
# tiene que quedar corriendo en una terminal
uv run python orchestration/pipeline.py
```

El [README de orchestration](orchestration/README.md) explica cómo levantar el servidor, la configuración, los horarios y qué pasa si algo falla.

### Dashboard con Metabase

Con los marts ya construidos, desde la raíz:

```bash
# Metabase en http://localhost:3000
docker compose -f metabase/docker-compose.yml up -d
```

El [README de metabase](metabase/README.md) explica cómo conectarlo a MotherDuck y armar el dashboard.

### Levantar y verificar los servicios

Con las dependencias instaladas, estos comandos desde la raíz juntan los pasos anteriores:

```bash
# levanta Metabase y el servidor de Prefect, y verifica todo
make levantar
# solo verifica, sin cambiar nada
make verificar
# atiende los horarios; tiene que quedar corriendo en una terminal
make pipeline
# solo los syncs de Airbyte
make sync
# dbt sin tests y con tests
make dbt-run
make dbt-build
# flujo completo de una fuente, con make pipeline corriendo
make flujo-open-meteo
# cuándo se cargó cada fuente por última vez
make dbt-freshness
# tests de Python, sin tocar los servicios
make test
# detiene Metabase y Prefect, sin borrar datos
make bajar
```

`make verificar` revisa los requisitos, el `.env`, Airbyte y sus connections, Prefect, Metabase, MotherDuck y la frescura de los datos, y junto a cada fallo indica cómo corregirlo. El detalle está en el [README de orchestration](orchestration/README.md#levantar-y-verificar-los-servicios).

### Documentación con linaje de columnas

dbt docs v2 se sirve en `http://127.0.0.1:8580`. Desde `clear_sky_py/`:

```bash
# escribe el linaje en target/info_schema/
uv run --env-file ../.env dbt compile --static-analysis strict --generate-info-schema
# genera el sitio sin recompilar
uv run --env-file ../.env dbt docs generate --no-compile
# sirve el sitio; Ctrl+C para detenerlo
uv run --env-file ../.env dbt docs serve
```

El `compile` con `--static-analysis strict --generate-info-schema` es necesario: con `dbt build --static-analysis strict` seguido de `dbt docs generate --no-compile`, el sitio queda sin linaje de columnas. El navegador necesita conexión a internet, porque el sitio carga DuckDB-WASM desde un CDN.

## Documentación por componente

| Componente | Tecnología | Qué explica su README |
|---|---|---|
| [airbyte/](airbyte/README.md) | Airbyte | Instalación, conectores, destino y connections |
| [clear_sky_py/](clear_sky_py/README.md) | dbt y MotherDuck | Conexión, comandos, macros y tests |
| [models/staging/](clear_sky_py/models/staging/README.md) | dbt | Fuentes crudas y cómo se ordenan |
| [models/intermediate/](clear_sky_py/models/intermediate/README.md) | dbt | Versiones de los asteroides y serie de horas |
| [models/marts/](clear_sky_py/models/marts/README.md) | dbt | Star Schema, reglas de negocio y limitaciones |
| [orchestration/](orchestration/README.md) | Prefect | Flow, horarios, reintentos y capturas |
| [metabase/](metabase/README.md) | Metabase | Conexión, dashboard y capturas |
| [metabase/queries/](metabase/queries/README.md) | SQL | Las consultas del dashboard |
| [docs/](docs/README.md) | — | Índice de las capturas y evidencias |

## Estructura de carpetas

```text
.
├── airbyte/                   # guía para configurar Airbyte, con su README
│   └── connectors/            # conectores de Open-Meteo y NASA NeoWs en YAML
├── clear_sky_py/              # proyecto dbt, con su README y uno por capa
│   ├── models/
│   │   ├── staging/           # fuentes raw (_sources.yml) y modelos stg_
│   │   ├── intermediate/      # modelos int_: versiones SCD 2 y serie de horas
│   │   └── marts/             # Star Schema: dim_ y fct_
│   ├── macros/                # id_fecha y generate_schema_name
│   ├── tests/                 # tests singulares
│   ├── analyses/              # consulta que responde la pregunta del caso de uso
│   ├── seeds/  snapshots/
│   ├── dbt_project.yml
│   ├── packages.yml           # dbt-expectations
│   ├── package-lock.yml
│   └── profiles.yml
├── orchestration/             # orquestación con Prefect, con su README
│   ├── pipeline.py            # flow de Prefect: sync de Airbyte, dbt build y sus horarios
│   ├── servicios.py           # levanta, verifica y baja los servicios locales
│   └── tests/                 # tests de Python con pytest
├── metabase/                  # Metabase con Docker, con su README
│   ├── docker-compose.yml     # servicio con el driver de DuckDB
│   └── queries/               # SQL de cada visualización del dashboard
├── docs/                      # evidencia del proyecto, con su README
│   ├── img/                   # portada, diagrama y capturas de dbt docs, Airbyte, Prefect, MotherDuck y Metabase
│   ├── dbt_build.txt          # salida de dbt build (64 de 64)
│   └── t7_metabase_dashboard_filtros.pdf   # dashboard con otros filtros
├── Makefile                   # atajos: make levantar, verificar y bajar
├── .env.example               # variables de entorno, sin secretos
├── pyproject.toml             # dependencias (uv)
├── uv.lock
├── .python-version
├── LICENSE
└── README.md
```

## Capturas

### T5.6: DAG generado por dbt docs

dbt docs v2 no muestra el DAG entero en una sola vista legible, así que el DAG va en dos capturas, una por fuente. Los dos caminos se encuentran en `int_horas_utc` y `dim_fecha`, la dimensión conformada que comparten los dos hechos. El [linaje de los nueve modelos](clear_sky_py/README.md#capas), en una sola vista, está en el README de dbt.

**NASA NeoWs:** raw → staging → intermediate (`int_horas_utc`, `int_asteroide_versiones`) → marts (`dim_fecha`, `dim_asteroide`, `fct_acercamiento_asteroide`).

![DAG de NASA NeoWs](docs/img/t5_6_dag_neows.png)

**Open-Meteo:** raw → staging → intermediate (`int_horas_utc`) → marts (`dim_fecha`, `fct_pronostico_por_ciudad`, `dim_ciudad`).

![DAG de Open-Meteo](docs/img/t5_6_dag_open_meteo.png)

### T6: resultado de `dbt build`

La tarea 6 pide que todos los tests pasen con `dbt build`. La corrida completa construye los 9 modelos y corre los 55 tests: 64 de 64 nodos con éxito. La salida está guardada, tal como la imprime dbt, en [docs/dbt_build.txt](docs/dbt_build.txt). Termina así:

```text
==================== Execution Summary =====================
Finished 'build' successfully for target 'dev' [23.5s]
Processed: 9 models | 55 tests
Summary: 64 total | 64 success
```

### T6.6: DAG con documentación generada

Como ejemplo de la documentación, `fct_acercamiento_asteroide`. dbt docs v2 la reparte en dos pestañas, así que son dos capturas.

**Pestaña General:** la descripción del modelo (grano, versión SCD 2 vigente en `fecha_extraccion` y deduplicación en las consultas) y su linaje. A la izquierda están los modelos y la fuente de los que depende (`dim_asteroide`, `int_asteroide_versiones`, `stg_nasa_neows__acercamiento_asteroide` y `neo_obtener_lista_asteroide`), y a la derecha, sus 7 tests.

![fct_acercamiento_asteroide: descripción y linaje](docs/img/t6_6_fct_acercamiento_general.png)

**Pestaña Columns:** las 6 columnas, con su tipo y su descripción.

![fct_acercamiento_asteroide: columnas documentadas](docs/img/t6_6_fct_acercamiento_columnas.png)

### T7.2: modelos de dbt en MotherDuck

Los nueve modelos están en los schemas `staging`, `intermediate` y `marts`; `staging` y `marts` equivalen a `main_staging` y `main_marts` del enunciado. La consulta también muestra la materialización de cada capa: vistas en staging e intermediate, y tablas en marts. En `raw` están las dos tablas que carga Airbyte.

![Consulta en MotherDuck con las tablas y vistas de cada schema](docs/img/t7_motherduck_schemas.png)

Las capturas de Airbyte y Prefect están en el [README de orchestration](orchestration/README.md), las del dashboard en el [README de metabase](metabase/README.md#capturas), y la lista de todas las imágenes, en el [README de docs](docs/README.md).

## Próximos pasos

- Mirar el clima de toda la noche y no solo la hora del acercamiento, agrupando por ciudad y `fecha_noche`. El Star Schema ya lo permite sin cambios.
- Avisar cuando falla una corrida, por correo o mensaje. Hoy hay que entrar a Prefect para enterarse.
- Ejecutar Airbyte y Prefect en un servidor o en la nube. Con el equipo apagado no se carga nada.
- Separar los entornos `dev` y `prod` en dbt. Hoy, probar un cambio reconstruye las mismas tablas que lee el dashboard.
- Hacer incrementales los hechos. Hoy los marts se reconstruyen enteros en cada corrida.
- Sumar CI con GitHub Actions. Hoy ningún control corre solo en cada push.
- Formatear el código Python con ruff. Hoy el estilo se revisa a mano.

## Créditos y fuentes de datos

- **Pronóstico del tiempo:** [Open-Meteo.com](https://open-meteo.com/), bajo licencia [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Se usa la API gratuita, con fines no comerciales.
- **Asteroides:** [NASA NeoWs](https://api.nasa.gov/) (Near Earth Object Web Service), de las NASA Open APIs.
- **Herramientas:** [Airbyte](https://airbyte.com/), [MotherDuck](https://motherduck.com/), [Prefect](https://www.prefect.io/), [dbt](https://www.getdbt.com/) y el paquete [dbt-expectations](https://hub.getdbt.com/metaplane/dbt_expectations/latest/).
- **Portada:** ilustración original del repositorio ([docs/img/portada.svg](docs/img/portada.svg)).

## Autor

**Jesús Oviedo Riquelme**. Maestría en Inteligencia Artificial y Análisis de Datos, Facultad Politécnica, Universidad Nacional de Asunción. Asunción, Paraguay, 2026.

## Licencia

El código de este repositorio se distribuye bajo la licencia MIT. Ver [LICENSE](LICENSE). Los datos de Open-Meteo y NASA no forman parte del repositorio y siguen las condiciones de sus fuentes.
