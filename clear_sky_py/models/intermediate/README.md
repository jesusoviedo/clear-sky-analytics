# Intermediate

Modelos de la capa intermediate de dbt, entre staging y marts. Preparan pasos del Star Schema de la tarea 4 sin cambiar su diseño.

| Modelo | Una fila es | Alimenta |
|---|---|---|
| `int_asteroide_versiones` | Una versión SCD 2 de un asteroide (`vigente_desde`, `vigente_hasta`, `es_actual`) | `dim_asteroide` |
| `int_pronostico_horas` | Una hora UTC con pronóstico | `dim_fecha` |

En `int_asteroide_versiones` se abre una versión nueva cada vez que NASA cambia algún atributo entre extracciones, y la anterior se cierra con la fecha de ese cambio. La versión vigente tiene `vigente_hasta` = 9999-12-31.
