# clear_sky_py

Proyecto dbt (v2) de clear-sky-analytics. Transforma los datos crudos que Airbyte carga en MotherDuck (`clear_sky_py.raw`) en un Star Schema para el caso de uso.

## Conexión

El perfil `clear_sky_py` está en [profiles.yml](profiles.yml). Usa el adaptador DuckDB contra `md:clear_sky_py`, con schema `main` y zona horaria UTC. El token se lee de `MOTHERDUCK_TOKEN`, definido en el `.env` de la raíz.

## Ejecución

Desde esta carpeta:

```bash
uv run --env-file ../.env dbt debug
uv run --env-file ../.env dbt deps
uv run --env-file ../.env dbt parse
uv run --env-file ../.env dbt source freshness
uv run --env-file ../.env dbt build
```

## Capas

- [staging](models/staging/README.md): fuentes raw; desanidar, castear y renombrar.
- [intermediate](models/intermediate/README.md): versiones SCD 2 de los asteroides y horas UTC para `dim_fecha`.
- [marts](models/marts/README.md): Star Schema (`dim_`, `fct_`).
