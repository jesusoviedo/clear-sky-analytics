# Dashboard con Metabase

Acá termina el recorrido: Metabase lee los marts que construye dbt y los muestra en un dashboard. De dónde salen esos datos está en el [README principal](../README.md#cómo-viaja-el-dato).

Metabase no se conecta a DuckDB ni a MotherDuck por sí solo. Por eso [docker-compose.yml](docker-compose.yml) usa la imagen de MotherDuck, que ya trae el [driver de DuckDB](https://github.com/motherduckdb/metabase_duckdb_driver).

La versión está fija en `0.65.10-duckdb2.0.1.0`: Metabase 0.65.10 con el driver 2.0.1.0. Para actualizar, se cambia ese tag en `docker-compose.yml` y se vuelve a correr `docker compose up -d`.

## Levantar y bajar

Hace falta Docker en marcha. Desde esta carpeta:

```bash
docker compose up -d   # levanta Metabase en segundo plano; la primera vez descarga la imagen
docker compose down    # lo baja sin borrar los datos
```

La interfaz queda en http://localhost:3000. La primera vez pide crear el usuario administrador.

Los usuarios, las preguntas y los dashboards se guardan en el volumen `metabase-data`, así que sobreviven a un `down`. Con `docker compose down -v` se borran.

## Conectar a MotherDuck

En la configuración de administrador, se agrega una base de datos con estos valores:

| Campo | Valor |
|---|---|
| Database type | `DuckDB` |
| Display name | `Clear Sky DWH` |
| Database file | `md:clear_sky_py` |
| Motherduck Token | Un token de MotherDuck, solo en este campo |
| Use DuckDB old_implicit_casting option | Activado (ya viene así) |

El token se escribe solo en la interfaz de Metabase: no va en `docker-compose.yml` ni en la ruta de la base.

## Qué tablas usar

Solo las del schema `marts`, que ya están tipadas, documentadas y probadas:

| Tabla | Qué tiene |
|---|---|
| `dim_ciudad` | Las ciudades del pronóstico |
| `dim_fecha` | Una fila por hora, con la hora local y si está en la ventana de observación |
| `dim_asteroide` | Los asteroides, con sus versiones |
| `fct_pronostico_por_ciudad` | El pronóstico por ciudad y hora |
| `fct_acercamiento_asteroide` | Los acercamientos a la Tierra |

Los dos hechos guardan todas las extracciones, así que cada consulta tiene que quedarse con la última. Cómo hacerlo, y qué significa cada regla, está en el [README de marts](../clear_sky_py/models/marts/README.md#reglas-de-negocio).

## Dashboard

**Pendiente.** Va a tener al menos 5 visualizaciones y 2 filtros. El SQL de cada visualización se guarda en [queries/](queries/README.md).

| Visualización | Tipo de gráfico | Qué responde | Consulta |
|---|---|---|---|
| Pendiente | | | |

| Filtro | Campo | A qué visualizaciones se aplica |
|---|---|---|
| Pendiente | | |

## Problemas conocidos

<!-- Completar a medida que aparezcan, con una tabla: Qué pasa | Causa | Qué hacer -->
