# Intermediate

Entre los datos ordenados de staging y el Star Schema quedan dos problemas por resolver. NASA corrige con el tiempo el diámetro, la magnitud y la clasificación de un asteroide, y el modelo tiene que recordar qué valía cada dato en cada momento. Además, el pronóstico cubre 7 días y los acercamientos 8, así que la dimensión de fechas no puede salir de una sola fuente.

Esta capa resuelve los dos problemas sin cambiar el Star Schema definido en el diseño (tarea 4), que se explica en el [README de marts](../marts/README.md). Deja listas las piezas que después usan `dim_asteroide` y `dim_fecha`.

| Modelo | Una fila es | Alimenta |
|---|---|---|
| `int_asteroide_versiones` | Una versión SCD 2 de un asteroide (`vigente_desde`, `vigente_hasta`, `es_actual`) | `dim_asteroide` |
| `int_horas_utc` | Una hora UTC, en una serie continua que cubre las dos fuentes | `dim_fecha` |

En `int_asteroide_versiones` se abre una versión nueva cada vez que NASA cambia algún atributo entre extracciones, y la anterior se cierra con la fecha de ese cambio. La versión vigente tiene `vigente_hasta` = 9999-12-31.

`int_horas_utc` genera una fila por hora entre la hora mínima y la máxima de las dos fuentes: las del pronóstico y las de los acercamientos, truncadas a la hora. Open-Meteo trae 7 días y NeoWs 8, así que si `dim_fecha` saliera solo del pronóstico, los acercamientos del día 8 quedarían sin su `id_fecha`. Al ser una serie continua, tampoco deja huecos cuando no hubo syncs.

## Linaje de columnas

`int_horas_utc` usa `range()` con timestamps, que DuckDB acepta pero que el análisis estático estricto de dbt v2 no reconoce. Por eso tiene `config(static_analysis='baseline')`, y como consecuencia ni `int_horas_utc` ni `dim_fecha` tienen linaje de columnas en la documentación. El DAG de modelos no se ve afectado, porque depende de los `ref`.
