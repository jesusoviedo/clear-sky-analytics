# Proyecto dbt `clear_sky_py`

Este es el corazón del pipeline. Airbyte deja en MotherDuck (`clear_sky_py.raw`) las respuestas de Open-Meteo y NASA NeoWs tal como llegan de las APIs: anidadas, con números escritos como texto y repetidas en cada sincronización. dbt (v2) las convierte, capa por capa, en un Star Schema que responde si va a estar despejado cuando pase un asteroide.

Cada capa tiene su propio schema en MotherDuck y su README. **Staging** ordena los datos de cada fuente, **intermediate** prepara las piezas que el modelo necesita y **marts** arma las dimensiones y los hechos. Los tests y la documentación acompañan a cada capa.

## Conexión

El perfil `clear_sky_py` está en [profiles.yml](profiles.yml). Usa el adaptador DuckDB contra `md:clear_sky_py`, con schema `main` y zona horaria UTC. El token se lee de `MOTHERDUCK_TOKEN`, definido en el `.env` de la raíz.

## Ejecución

Desde esta carpeta:

```bash
# verifica la conexión a MotherDuck
uv run --env-file ../.env dbt debug
# instala dbt_expectations y su dependencia dbt_date
uv run --env-file ../.env dbt deps
# valida el proyecto dbt
uv run --env-file ../.env dbt parse
# frescura de las tablas raw
uv run --env-file ../.env dbt source freshness
# construye los modelos y corre todos los tests
uv run --env-file ../.env dbt build
```

Desde la raíz del repositorio, la frescura también se consulta con `make dbt-freshness`, y `make verificar` la incluye en sus [chequeos](../orchestration/README.md#levantar-y-verificar-los-servicios).

Para generar y ver la documentación con linaje de columnas, seguí la sección [Documentación con linaje de columnas](../README.md#documentación-con-linaje-de-columnas) del README principal.

## Capas

- [staging](models/staging/README.md): fuentes raw; desanidar, castear y renombrar.
- [intermediate](models/intermediate/README.md): versiones SCD 2 de los asteroides y horas UTC para `dim_fecha`.
- [marts](models/marts/README.md): Star Schema (`dim_`, `fct_`).

Cada flecha es un `ref()` o un `source()`:

```mermaid
flowchart LR
    subgraph raw
        om[("om_obtener_prediccion")]
        neo[("neo_obtener_lista_asteroide")]
    end
    subgraph staging
        stg_om["stg_open_meteo__prediccion"]
        stg_neo["stg_nasa_neows__acercamiento_asteroide"]
    end
    subgraph intermediate
        horas["int_horas_utc"]
        versiones["int_asteroide_versiones"]
    end
    subgraph marts
        ciudad["dim_ciudad"]
        pronostico["fct_pronostico_por_ciudad"]
        fecha["dim_fecha"]
        asteroide["dim_asteroide"]
        acercamiento["fct_acercamiento_asteroide"]
    end

    om --> stg_om
    neo --> stg_neo
    stg_om --> horas
    stg_neo --> horas
    stg_neo --> versiones
    stg_om --> ciudad
    stg_om --> pronostico
    horas --> fecha
    versiones --> asteroide
    asteroide --> acercamiento
    stg_neo --> acercamiento

    classDef fuente fill:#e8edfa,stroke:#5b6b9e,color:#10204a
    classDef stg fill:#c7d3f0,stroke:#5b6b9e,color:#10204a
    classDef inter fill:#2b4084,stroke:#8fa3da,color:#ffffff
    classDef mart fill:#ffcf87,stroke:#b8863f,color:#10204a
    class om,neo fuente
    class stg_om,stg_neo stg
    class horas,versiones inter
    class ciudad,pronostico,fecha,asteroide,acercamiento mart
```

Los dos hechos se unen a `dim_fecha` por `id_fecha`, que cada uno calcula con la macro `id_fecha`, sin un `ref()` hacia la dimensión.

## Consulta del caso de uso

[acercamientos_observables.sql](analyses/acercamientos_observables.sql) responde la pregunta del proyecto: qué acercamientos de los próximos 7 días caen de noche, con cielo despejado, y desde qué ciudad. Está en `analyses/`, así que `dbt build` no la ejecuta. Para ver el resultado:

```bash
uv run --env-file ../.env dbt show --select acercamientos_observables --limit 100
```

El resultado cambia con cada carga y puede salir vacío, si ningún acercamiento cumple las condiciones.

## Macros

- [generate_schema_name](macros/generate_schema_name.sql): hace que cada capa use su schema tal como está escrito en [dbt_project.yml](dbt_project.yml) (`staging`, `intermediate`, `marts`). Sin ella, dbt le agregaría adelante el del perfil, como en `main_staging`.
- [id_fecha](macros/id_fecha.sql): arma la clave de `dim_fecha` (`AAAAMMDDHH`) a partir de un timestamp. La usan `dim_fecha` y los dos hechos, así la regla está en un solo lugar.

## Tests

- **Genéricos:** en los `.yml` de cada capa (`unique`, `not_null`, `accepted_values`, `relationships`).
- **dbt-expectations:** instalado con [packages.yml](packages.yml); sus tests están en [_marts.yml](models/marts/_marts.yml).
- **Singulares:** en [tests/](tests/). Cada uno devuelve filas solo si se rompe la regla que protege; el detalle está en los README de [staging](models/staging/README.md) y [marts](models/marts/README.md).

`dbt build` construye los modelos y corre todos los tests.

## Capturas

### T5.6: DAG generado por dbt docs

dbt docs v2 no muestra el DAG entero en una sola vista legible, así que el DAG va en dos capturas, una por fuente. Los dos caminos se encuentran en `int_horas_utc` y `dim_fecha`, la dimensión conformada que comparten los dos hechos. El [linaje de los nueve modelos](#capas) se ve en una sola vista en «Capas».

**NASA NeoWs:** raw → staging → intermediate (`int_horas_utc`, `int_asteroide_versiones`) → marts (`dim_fecha`, `dim_asteroide`, `fct_acercamiento_asteroide`).

![DAG de NASA NeoWs](../docs/img/t5_6_dag_neows.png)

**Open-Meteo:** raw → staging → intermediate (`int_horas_utc`) → marts (`dim_fecha`, `fct_pronostico_por_ciudad`, `dim_ciudad`).

![DAG de Open-Meteo](../docs/img/t5_6_dag_open_meteo.png)

### T6: resultado de `dbt build`

La tarea 6 pide que todos los tests pasen con `dbt build`. La corrida completa construye los 9 modelos y corre los 55 tests: 64 de 64 nodos con éxito. La salida está guardada, tal como la imprime dbt, en [docs/dbt_build.txt](../docs/dbt_build.txt). Termina así:

```text
==================== Execution Summary =====================
Finished 'build' successfully for target 'dev' [23.5s]
Processed: 9 models | 55 tests
Summary: 64 total | 64 success
```

### T6.6: DAG con documentación generada

Como ejemplo de la documentación, `fct_acercamiento_asteroide`. dbt docs v2 la reparte en dos pestañas, así que son dos capturas.

**Pestaña General:** la descripción del modelo (grano, versión SCD 2 vigente en `fecha_extraccion` y deduplicación en las consultas) y su linaje. A la izquierda están los modelos y la fuente de los que depende (`dim_asteroide`, `int_asteroide_versiones`, `stg_nasa_neows__acercamiento_asteroide` y `neo_obtener_lista_asteroide`), y a la derecha, sus 7 tests.

![fct_acercamiento_asteroide: descripción y linaje](../docs/img/t6_6_fct_acercamiento_general.png)

**Pestaña Columns:** las 6 columnas, con su tipo y su descripción.

![fct_acercamiento_asteroide: columnas documentadas](../docs/img/t6_6_fct_acercamiento_columnas.png)

### T7.2: modelos de dbt en MotherDuck

Los nueve modelos están en los schemas `staging`, `intermediate` y `marts`; `staging` y `marts` equivalen a `main_staging` y `main_marts` del enunciado. La consulta también muestra la materialización de cada capa: vistas en staging e intermediate, y tablas en marts. En `raw` están las dos tablas que carga Airbyte.

![Consulta en MotherDuck con las tablas y vistas de cada schema](../docs/img/t7_motherduck_schemas.png)
