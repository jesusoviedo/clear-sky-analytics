# Staging

Las APIs no entregan los datos listos para analizar. Open-Meteo manda, por cada ciudad, 168 horas de pronóstico guardadas como listas paralelas dentro de un JSON. NeoWs anida cada acercamiento en otra lista y escribe las distancias y velocidades como texto. Y como Airbyte agrega filas en cada sincronización, la misma ciudad o el mismo asteroide aparece una vez por extracción.

Staging es el primer paso para ordenar todo eso. Desanida las listas, castea cada valor a su tipo, elige una unidad por concepto y renombra las columnas a español, sin descartar ninguna extracción. Hay un modelo por fuente: `stg_open_meteo__prediccion` y `stg_nasa_neows__acercamiento_asteroide`.

## Fuente `raw`

Definida en [_sources.yml](_sources.yml), con freshness configurada sobre `_airbyte_extracted_at`.

| Tabla | Una fila es |
|---|---|
| `om_obtener_prediccion` | Una ciudad en una sync, con 168 horas de pronóstico en listas dentro de `hourly` |
| `neo_obtener_lista_asteroide` | Un asteroide en una sync, con su acercamiento dentro de la lista `close_approach_data` |

Las syncs son Append, así que la misma ciudad o el mismo asteroide aparece una vez por extracción.

`_airbyte_extracted_at` es un timestamp sin zona horaria y está en UTC (confirmado con una query).
Por eso se puede ignorar el warning `dbt9002` de `dbt source freshness`, que avisa que asume UTC.

## Qué hace staging

- **Desanidar:** `hourly` (listas paralelas `time`, `temperature_2m`, `precipitation`, `cloud_cover`) y `close_approach_data`.
- **Castear:** en `close_approach_data`, `miss_distance` y `relative_velocity` llegan como texto. `close_approach_date_full` se convierte en timestamp UTC.
- **Renombrar:** nombres en español y en snake_case.
- **Una unidad por concepto, en el nombre de la columna:** de los JSON con varias unidades se toma una sola (km, km/h). Los nombres llevan la unidad, como `temperatura_celsius`, `precipitacion_mm` y `nubosidad_pct`.
- **Conservar `_airbyte_extracted_at`** como `fecha_extraccion`, porque distingue las versiones de un mismo pronóstico o acercamiento.

## Columnas descartadas

- `_airbyte_meta`: control de Airbyte.
- `generationtime_ms`: lo que tardó Open-Meteo en responder; no es un dato de negocio.
- `hourly_units`: las unidades de cada lista. No pasa a staging, pero un test sobre la tabla cruda controla que no cambien.
- `timezone`, `timezone_abbreviation` y `utc_offset_seconds`: se piden en UTC y son constantes (GMT, 0).
- `neo_reference_id`: repite `id`.
- `orbiting_body`: siempre `Earth`.
- `close_approach_date` y `epoch_date_close_approach`: repiten el instante de `close_approach_date_full`.

`_airbyte_raw_id` también es de control, pero se conserva como `id_registro_airbyte`: es la clave técnica de los tests de unicidad y no llega al Star Schema.

## Tests singulares

Además de los tests genéricos de [_sources.yml](_sources.yml) y [_staging.yml](_staging.yml), estos tests singulares (en `clear_sky_py/tests/`) protegen la fuente y staging:

| Test | Qué protege |
|---|---|
| [assert_raw_neo_sin_api_key](../../tests/assert_raw_neo_sin_api_key.sql) | Ninguna fila cruda de NeoWs contiene la API key de NASA. Si el conector dejara de quitar `links` y `sentry_data`, la key quedaría guardada en claro. Usa `config(static_analysis='baseline')` porque el análisis estricto no reconoce la conversión de la fila entera a texto. |
| [assert_om_hourly_units_esperadas](../../tests/assert_om_hourly_units_esperadas.sql) | `hourly_units` trae `iso8601`, `°C`, `mm` y `%`. Detecta si Open-Meteo cambia de unidad; en ese caso, se normaliza en staging. |
| [assert_stg_om_168_horas_por_registro](../../tests/assert_stg_om_168_horas_por_registro.sql) | El desanidado de `hourly` no pierde ni duplica horas: 168 por registro de Airbyte. |
