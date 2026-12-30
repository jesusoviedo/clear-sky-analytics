# Marts

Acá se responde la pregunta del caso de uso. Hay dos procesos de negocio, el pronóstico del tiempo y el acercamiento de asteroides, así que el Star Schema (Kimball) tiene dos tablas de hechos. Las une `dim_fecha`, una dimensión conformada: los dos hechos apuntan a la misma fila cuando ocurren en la misma hora UTC, y eso permite cruzarlos (drill-across).

Para saber qué acercamientos se pueden observar, una consulta toma la última versión de cada acercamiento y de cada pronóstico, los cruza por `id_fecha` y se queda con las horas que están en la ventana de observación y tienen el cielo despejado. Es lo que hace [acercamientos_observables.sql](../../analyses/acercamientos_observables.sql).

Los modelos se materializan como tablas en el schema `marts`; la documentación y los tests están en [_marts.yml](_marts.yml).

## Diagrama

```mermaid
erDiagram
    dim_ciudad ||--o{ fct_pronostico_por_ciudad : id_ciudad
    dim_fecha ||--o{ fct_pronostico_por_ciudad : id_fecha
    dim_fecha ||--o{ fct_acercamiento_asteroide : id_fecha
    dim_asteroide ||--o{ fct_acercamiento_asteroide : sk_asteroide

    dim_ciudad {
        varchar id_ciudad PK
        varchar ciudad
        double latitud
        double longitud
        double elevacion_m
    }
    dim_fecha {
        bigint id_fecha PK
        date fecha_utc
        bigint hora_utc
        timestamp fecha_hora_local
        boolean es_ventana_observacion
        date fecha_noche
    }
    dim_asteroide {
        varchar sk_asteroide PK
        varchar id_asteroide
        varchar nombre_asteroide
        double diametro_min_km
        double diametro_max_km
        boolean es_potencialmente_peligroso
        timestamp vigente_desde
        timestamp vigente_hasta
        boolean es_actual
    }
    fct_pronostico_por_ciudad {
        varchar id_ciudad FK
        bigint id_fecha FK
        timestamp fecha_extraccion
        double temperatura_celsius
        double precipitacion_mm
        double nubosidad_pct
        boolean es_cielo_despejado
    }
    fct_acercamiento_asteroide {
        varchar sk_asteroide FK
        bigint id_fecha FK
        timestamp fecha_hora_acercamiento_utc
        timestamp fecha_extraccion
        double distancia_minima_km
        double velocidad_relativa_kmh
    }
```

`dim_asteroide` muestra sus columnas principales; la lista completa está en [_marts.yml](_marts.yml).

## Modelos

| Modelo | Grano y decisiones |
|---|---|
| `fct_pronostico_por_ciudad` | Una fila = ciudad × hora pronosticada × `fecha_extraccion`. Medidas sin agregar: `temperatura_celsius`, `precipitacion_mm` y `nubosidad_pct`. `es_cielo_despejado` se calcula al cargar. |
| `fct_acercamiento_asteroide` | Una fila = un acercamiento de un asteroide según una extracción. `id_fecha` sale de truncar a la hora el acercamiento en UTC. Apunta a la versión de `dim_asteroide` vigente en su `fecha_extraccion`. Medidas: `distancia_minima_km` y `velocidad_relativa_kmh`. Se guardan todas las versiones. |
| `dim_fecha` | Una fila por hora UTC. Sale de `int_horas_utc`, una serie continua que cubre las horas de las dos fuentes. PK `id_fecha` = `AAAAMMDDHH`, calculada del timestamp. Tiene `fecha_utc`, `hora_utc`, `fecha_hora_local`, `es_ventana_observacion` y `fecha_noche`. |
| `dim_ciudad` | Una fila por ciudad. `id_ciudad` = hash md5 del nombre en minúsculas. Tiene latitud, longitud y `elevacion_m`, tomadas de la última extracción: si Open-Meteo las ajustara, la ciudad no se duplica. Los nombres van sin tilde (`Asuncion`, `Encarnacion`), tal como los carga el conector. |
| `dim_asteroide` | Sale de `int_asteroide_versiones`. SCD tipo 2: abre una versión nueva cuando NASA cambia el nombre, la URL, el diámetro, la magnitud o las marcas de peligro y Sentry. PK `sk_asteroide` = md5(`id_asteroide` + `vigente_desde`). Tiene `vigente_desde`, `vigente_hasta` (9999-12-31 para la versión vigente) y `es_actual`. |

## Reglas de negocio

- **Cielo despejado:** `es_cielo_despejado = nubosidad_pct ≤ 25` (2 octas). Solo mira la nubosidad; la precipitación queda en su propia columna.
- **Hora local:** `fecha_hora_local` = UTC−3.
- **Ventana de observación:** `es_ventana_observacion` es verdadero si la hora local es ≥ 20 o ≤ 5. La hora de las 05:00 entra y la de las 06:00 no.
- **Noche:** `fecha_noche` asigna la madrugada a la noche anterior (si la hora local es < 12, fecha local − 1 día).
- **Deduplicación:** se hace en las consultas, con la última `fecha_extraccion`, por `id_ciudad` e `id_fecha` en el pronóstico y por `id_asteroide` e `id_fecha` en los acercamientos. Se usa la clave natural para no separar las versiones SCD 2 de un mismo asteroide.

## Tests

[_marts.yml](_marts.yml) tiene los tests genéricos (`unique` y `not_null` en las PK, `accepted_values` en `dim_ciudad.ciudad` y `relationships` en las FK) y los de dbt-expectations: 2 ciudades en `dim_ciudad`, `hora_utc` entre 0 y 23, `id_fecha` de tipo bigint y `nubosidad_pct` entre 0 y 100.

Estos tests singulares (en `clear_sky_py/tests/`) protegen las reglas de negocio:

| Test | Qué protege |
|---|---|
| [assert_dim_fecha_tabla_3](../../tests/assert_dim_fecha_tabla_3.sql) | `dim_fecha` reproduce cinco horas de ejemplo definidas en el diseño del modelo (tarea 4): la ventana de observación (las 05:00 entra y las 06:00 no) y la madrugada asignada a la noche anterior. |
| [assert_dim_fecha_sin_huecos](../../tests/assert_dim_fecha_sin_huecos.sql) | `dim_fecha` es una serie continua de horas, así que cubre los acercamientos del día 8 y los períodos sin syncs. |
| [assert_dim_asteroide_scd2_valido](../../tests/assert_dim_asteroide_scd2_valido.sql) | El SCD 2: una sola versión actual por asteroide, coherente con `vigente_hasta` = 9999-12-31, y versiones sin solapamientos ni huecos. |
| [assert_fct_acercamiento_sin_perdidas](../../tests/assert_fct_acercamiento_sin_perdidas.sql) | El join con la versión vigente en `fecha_extraccion` no pierde ni duplica acercamientos. |
| [assert_fct_pronostico_cielo_despejado](../../tests/assert_fct_pronostico_cielo_despejado.sql) | `es_cielo_despejado` coincide siempre con `nubosidad_pct ≤ 25`. |

## One Big Table (opción)

`obt_acercamientos_clima` tiene una fila por acercamiento × ciudad, con la última versión del acercamiento, del asteroide y del pronóstico de esa hora. No se construye por ahora. Queda como opción si el contexto cambia: si el negocio pide muchos cambios o respuestas rápidas y no hay recursos técnicos suficientes para cubrir la demanda, se construiría encima de la estrella como mart (enfoque híbrido), para que los usuarios consulten sin joins.

## Limitaciones

- **Posición en el cielo:** NeoWs no trae ascensión recta ni declinación, así que no se sabe si el asteroide está sobre el horizonte de Paraguay ni si es visible.
- **Escala de tiempo:** `close_approach_date_full` se toma como UTC, aunque JPL suele usar TDB (alrededor de un minuto de diferencia). Solo cambia la hora asignada si el acercamiento cae en el último minuto de una hora.
- **Corrección de la hora de un acercamiento:** se deduplica por `id_asteroide` e `id_fecha`, que es la hora. Si entre dos extracciones NASA mueve un acercamiento a otra hora (de 02:58 a 03:01), las consultas conservan las dos versiones. Al 28 de diciembre de 2026 no había pasado: de 157 acercamientos vistos en más de un día, ninguno cambió de instante.
- **Un asteroide con dos `id_asteroide`:** NeoWs puede devolver el mismo objeto con su designación provisional y con la numerada. Por ejemplo, 2020 KW7 aparece como `54017449` «(2020 KW7)» y como `2679757` «679757 (2020 KW7)», con el mismo acercamiento. Como el modelo identifica cada asteroide por `id_asteroide`, se cuentan como dos asteroides y el acercamiento aparece dos veces en las consultas.
- **Sin linaje de columnas en `dim_fecha`:** sale de `int_horas_utc`, que usa `config(static_analysis='baseline')` porque el análisis estático estricto de dbt v2 no reconoce `range()` con timestamps. Por eso la documentación no muestra el linaje de columnas de `dim_fecha`, aunque el DAG de modelos sí la conecta.
- **Clima de toda la noche:** se mira la hora del acercamiento. Como mejora futura, se puede agrupar por ciudad y `fecha_noche` para ver la nubosidad de toda la noche.
