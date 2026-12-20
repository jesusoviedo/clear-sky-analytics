# clear-sky-analytics

## Caso de uso

¿Va a estar despejado en una ciudad de Paraguay cuando pase un asteroide cerca de la Tierra?

El proyecto cruza dos fuentes:

- **Open-Meteo**: pronóstico horario de temperatura, precipitación y nubosidad para Asunción y Encarnación.
- **NASA NeoWs**: asteroides que se acercan a la Tierra, con su fecha y hora de máximo acercamiento, distancia, velocidad, tamaño y peligrosidad.

## Arquitectura

Airbyte → MotherDuck raw → dbt staging → intermediate → Star Schema (marts: `dim_` y `fct_`)

- **Extracción y carga (Airbyte):** dos conectores hechos con el Connector Builder. Los dos usan Full Refresh | Append, sin PK, así que cada sync agrega filas.

  | Fuente | Tabla en `raw` | Frecuencia |
  |---|---|---|
  | Open-Meteo (`/v1/forecast`) | `om_obtener_prediccion` | Cada hora (UTC) |
  | NASA NeoWs (`/neo/rest/v1/feed`) | `neo_obtener_lista_asteroide` | Diaria, 07:00 de Paraguay |

  NeoWs trae una ventana de hoy + 7 días.
- **Almacenamiento (MotherDuck):** la base es `clear_sky_py`. Airbyte escribe en el schema `raw`, con un prefijo por fuente (`om_`, `neo_`). dbt escribe en otros schemas, sin mezclarse con los datos crudos.
- **Transformación (dbt):** staging desanida, castea y renombra. Intermediate prepara pasos del Star Schema: las versiones SCD 2 de los asteroides y las horas UTC de `dim_fecha`. Se guardan todas las versiones de cada extracción (`fecha_extraccion`). La deduplicación, que se queda con la última `fecha_extraccion` por clave natural, se hace en las consultas.
- **Modelo analítico:** Star Schema (Kimball), con dos tablas de hechos y la dimensión conformada `dim_fecha`. La One Big Table `obt_acercamientos_clima` queda como opción. El detalle está en [clear_sky_py/models/marts](clear_sky_py/models/marts/README.md).
- **Próximos pasos:** tests de dbt, orquestación con Prefect y reportes en Metabase.

## Requisitos

- Python 3.14 (fijado en `.python-version`).
- [uv](https://docs.astral.sh/uv/).
- dbt v2 (`dbt~=2.0.20` en `pyproject.toml`), instalado por uv.
- Una cuenta de MotherDuck con la base `clear_sky_py`, cargada por Airbyte.
- Un archivo `.env` en la raíz con `MOTHERDUCK_TOKEN`. Git lo ignora y no se versiona.

## Cómo correrlo

```bash
uv sync
cd clear_sky_py
uv run --env-file ../.env dbt debug             # verifica la conexión a MotherDuck
uv run --env-file ../.env dbt deps              # instala dbt-expectations
uv run --env-file ../.env dbt parse             # valida el proyecto
uv run --env-file ../.env dbt source freshness  # frescura de las tablas raw
uv run --env-file ../.env dbt build             # construye los modelos y corre todos los tests
```

Documentación con linaje de columnas (dbt docs v2, en `http://127.0.0.1:8580`):

```bash
# desde clear_sky_py/
uv run --env-file ../.env dbt compile --static-analysis strict --generate-info-schema  # escribe el linaje en target/info_schema/
uv run --env-file ../.env dbt docs generate --no-compile                               # genera el sitio sin recompilar
uv run --env-file ../.env dbt docs serve                                               # sirve el sitio; Ctrl+C para detenerlo
```

El `compile` con `--static-analysis strict --generate-info-schema` es necesario: con `dbt build --static-analysis strict` seguido de `dbt docs generate --no-compile`, el sitio queda sin linaje de columnas. El navegador necesita conexión a internet, porque el sitio carga DuckDB-WASM desde un CDN.

## Estructura de carpetas

```text
.
├── clear_sky_py/          # proyecto dbt
│   ├── models/
│   │   ├── staging/       # fuentes raw (_sources.yml) y modelos stg_
│   │   ├── intermediate/  # modelos int_ (pasos previos del Star Schema)
│   │   └── marts/         # Star Schema (dim_, fct_)
│   ├── analyses/  macros/  seeds/  snapshots/  tests/
│   ├── dbt_project.yml
│   └── profiles.yml
├── docs/                  # documentación; capturas en docs/img/
├── pyproject.toml         # dependencias (uv)
├── uv.lock
└── .python-version
```

## Consigna → archivo

| Consigna | Archivo |
|---|---|
| T5.1 | Proyecto dbt (v2): [dbt_project.yml](clear_sky_py/dbt_project.yml), [profiles.yml](clear_sky_py/profiles.yml) |
| T5.2 | [stg_open_meteo__prediccion.sql](clear_sky_py/models/staging/stg_open_meteo__prediccion.sql), [stg_nasa_neows__acercamiento_asteroide.sql](clear_sky_py/models/staging/stg_nasa_neows__acercamiento_asteroide.sql) |
| T5.3 | [int_asteroide_versiones.sql](clear_sky_py/models/intermediate/int_asteroide_versiones.sql), [int_horas_utc.sql](clear_sky_py/models/intermediate/int_horas_utc.sql) |
| T5.4 | Star Schema: [dim_ciudad.sql](clear_sky_py/models/marts/dim_ciudad.sql), [dim_fecha.sql](clear_sky_py/models/marts/dim_fecha.sql), [dim_asteroide.sql](clear_sky_py/models/marts/dim_asteroide.sql), [fct_pronostico_por_ciudad.sql](clear_sky_py/models/marts/fct_pronostico_por_ciudad.sql), [fct_acercamiento_asteroide.sql](clear_sky_py/models/marts/fct_acercamiento_asteroide.sql) |
| T5.5 | [_sources.yml](clear_sky_py/models/staging/_sources.yml) |
| T5.6 | [t5_6_dag_neows.png](docs/img/t5_6_dag_neows.png), [t5_6_dag_open_meteo.png](docs/img/t5_6_dag_open_meteo.png) (ver «Capturas») |
| T6.1 | [packages.yml](clear_sky_py/packages.yml) y [package-lock.yml](clear_sky_py/package-lock.yml) (`dbt_expectations` 0.10.10, instalado con `dbt deps`) |
| T6.2 | [_sources.yml](clear_sky_py/models/staging/_sources.yml), [_staging.yml](clear_sky_py/models/staging/_staging.yml), [_intermediate.yml](clear_sky_py/models/intermediate/_intermediate.yml), [_marts.yml](clear_sky_py/models/marts/_marts.yml) |
| T6.3 | 4 tests en [_marts.yml](clear_sky_py/models/marts/_marts.yml): `expect_table_row_count_to_equal` (`dim_ciudad`), `expect_column_values_to_be_between` (`dim_fecha.hora_utc` y `fct_pronostico_por_ciudad.nubosidad_pct`), `expect_column_values_to_be_of_type` (`dim_fecha.id_fecha`) |
| T6.4 | [assert_raw_neo_sin_api_key.sql](clear_sky_py/tests/assert_raw_neo_sin_api_key.sql), [assert_om_hourly_units_esperadas.sql](clear_sky_py/tests/assert_om_hourly_units_esperadas.sql), [assert_stg_om_168_horas_por_registro.sql](clear_sky_py/tests/assert_stg_om_168_horas_por_registro.sql), [assert_dim_fecha_tabla_3.sql](clear_sky_py/tests/assert_dim_fecha_tabla_3.sql), [assert_dim_fecha_sin_huecos.sql](clear_sky_py/tests/assert_dim_fecha_sin_huecos.sql), [assert_dim_asteroide_scd2_valido.sql](clear_sky_py/tests/assert_dim_asteroide_scd2_valido.sql), [assert_fct_acercamiento_sin_perdidas.sql](clear_sky_py/tests/assert_fct_acercamiento_sin_perdidas.sql), [assert_fct_pronostico_cielo_despejado.sql](clear_sky_py/tests/assert_fct_pronostico_cielo_despejado.sql) |
| T6.5 | [_sources.yml](clear_sky_py/models/staging/_sources.yml), [_staging.yml](clear_sky_py/models/staging/_staging.yml), [_intermediate.yml](clear_sky_py/models/intermediate/_intermediate.yml), [_marts.yml](clear_sky_py/models/marts/_marts.yml) |
| T6.6 | [t6_6_fct_acercamiento_general.png](docs/img/t6_6_fct_acercamiento_general.png), [t6_6_fct_acercamiento_columnas.png](docs/img/t6_6_fct_acercamiento_columnas.png) (ver «Capturas») |

## Capturas

### T5.6: DAG generado por dbt docs

El DAG se muestra en dos capturas, una por fuente, porque dbt docs v2 no entra en una sola vista legible. Las dos se juntan en `int_horas_utc` y `dim_fecha`, la dimensión conformada que comparten los dos hechos.

**NASA NeoWs:** raw → staging → intermediate (`int_horas_utc`, `int_asteroide_versiones`) → marts (`dim_fecha`, `dim_asteroide`, `fct_acercamiento_asteroide`).

![DAG de NASA NeoWs](docs/img/t5_6_dag_neows.png)

**Open-Meteo:** raw → staging → intermediate (`int_horas_utc`) → marts (`dim_fecha`, `fct_pronostico_por_ciudad`, `dim_ciudad`).

![DAG de Open-Meteo](docs/img/t5_6_dag_open_meteo.png)

### T6.6: DAG con documentación generada

La documentación de `fct_acercamiento_asteroide` en dbt docs v2 se reparte en dos pestañas, así que son dos capturas.

**Pestaña General:** la descripción del modelo (grano, versión SCD 2 vigente en `fecha_extraccion` y deduplicación en las consultas) y su linaje. Arriba están los modelos y la fuente de los que depende (`dim_asteroide`, `int_asteroide_versiones`, `stg_nasa_neows__acercamiento_asteroide` y `neo_obtener_lista_asteroide`), y abajo sus 7 tests.

![fct_acercamiento_asteroide: descripción y linaje](docs/img/t6_6_fct_acercamiento_general.png)

**Pestaña Columns:** las 6 columnas, con su tipo y su descripción.

![fct_acercamiento_asteroide: columnas documentadas](docs/img/t6_6_fct_acercamiento_columnas.png)
