# clear-sky-analytics

## Caso de uso

¿Va a estar despejado en una ciudad de Paraguay cuando pase un asteroide cerca de la Tierra?

El proyecto cruza dos fuentes:

- **Open-Meteo**: pronóstico horario de temperatura, precipitación y nubosidad para Asunción y Encarnación.
- **NASA NeoWs**: asteroides que se acercan a la Tierra, con su fecha y hora de máximo acercamiento, distancia, velocidad, tamaño y peligrosidad.

## Arquitectura

Airbyte → MotherDuck raw → dbt staging → Star Schema (marts: `dim_` y `fct_`)

- **Extracción y carga (Airbyte):** dos conectores hechos con el Connector Builder. Los dos usan Full Refresh | Append, sin PK, así que cada sync agrega filas.

  | Fuente | Tabla en `raw` | Frecuencia |
  |---|---|---|
  | Open-Meteo (`/v1/forecast`) | `om_obtener_prediccion` | Cada hora (UTC) |
  | NASA NeoWs (`/neo/rest/v1/feed`) | `neo_obtener_lista_asteroide` | Diaria, 07:00 de Paraguay |

  NeoWs trae una ventana de hoy + 7 días.
- **Almacenamiento (MotherDuck):** la base es `clear_sky_py`. Airbyte escribe en el schema `raw`, con un prefijo por fuente (`om_`, `neo_`). dbt escribe en otros schemas, sin mezclarse con los datos crudos.
- **Transformación (dbt):** staging desanida, castea y renombra. Se guardan todas las versiones de cada extracción (`fecha_extraccion`). La deduplicación, que se queda con la última `fecha_extraccion` por clave natural, se hace en las consultas.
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
uv run --env-file ../.env dbt parse             # valida el proyecto
uv run --env-file ../.env dbt source freshness  # frescura de las tablas raw
```

## Estructura de carpetas

```text
.
├── clear_sky_py/          # proyecto dbt
│   ├── models/
│   │   ├── staging/       # fuentes raw (_sources.yml) y modelos stg_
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
| T5.1 |  |
| T5.2 |  |
| T5.3 |  |
| T5.4 |  |
| T5.5 |  |
| T5.6 |  |
| T6.1 |  |
| T6.2 |  |
| T6.3 |  |
| T6.4 |  |
| T6.5 |  |
| T6.6 |  |

## Capturas
