# Proyecto dbt `clear_sky_py`

Este es el corazón del pipeline. Airbyte deja en MotherDuck (`clear_sky_py.raw`) las respuestas de Open-Meteo y NASA NeoWs tal como llegan de las APIs: anidadas, con números escritos como texto y repetidas en cada sincronización. dbt (v2) las convierte, capa por capa, en un Star Schema que responde si va a estar despejado cuando pase un asteroide.

Cada capa tiene su propio schema en MotherDuck y su README. **Staging** ordena los datos de cada fuente, **intermediate** prepara las piezas que el modelo necesita y **marts** arma las dimensiones y los hechos. Los tests y la documentación acompañan a cada capa.

## Conexión

El perfil `clear_sky_py` está en [profiles.yml](profiles.yml). Usa el adaptador DuckDB contra `md:clear_sky_py`, con schema `main` y zona horaria UTC. El token se lee de `MOTHERDUCK_TOKEN`, definido en el `.env` de la raíz.

## Ejecución

Desde esta carpeta:

```bash
uv run --env-file ../.env dbt debug             # verifica la conexión a MotherDuck
uv run --env-file ../.env dbt deps              # instala dbt_expectations y su dependencia dbt_date
uv run --env-file ../.env dbt parse             # valida el proyecto dbt
uv run --env-file ../.env dbt source freshness  # frescura de las tablas raw
uv run --env-file ../.env dbt build             # construye los modelos y corre todos los tests
```

Para generar y ver la documentación con linaje de columnas, seguí la sección [Documentación con linaje de columnas](../README.md#documentación-con-linaje-de-columnas) del README principal.

## Capas

- [staging](models/staging/README.md): fuentes raw; desanidar, castear y renombrar.
- [intermediate](models/intermediate/README.md): versiones SCD 2 de los asteroides y horas UTC para `dim_fecha`.
- [marts](models/marts/README.md): Star Schema (`dim_`, `fct_`).

## Tests

- **Genéricos:** en los `.yml` de cada capa (`unique`, `not_null`, `accepted_values`, `relationships`).
- **dbt-expectations:** instalado con [packages.yml](packages.yml); sus tests están en [_marts.yml](models/marts/_marts.yml).
- **Singulares:** en [tests/](tests/). Cada uno devuelve filas solo si se rompe la regla que protege; el detalle está en los README de [staging](models/staging/README.md) y [marts](models/marts/README.md).

`dbt build` construye los modelos y corre todos los tests.
