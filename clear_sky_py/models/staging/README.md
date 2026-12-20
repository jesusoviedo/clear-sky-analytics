# Staging

Modelos de la capa staging de dbt.
Parten de los datos raw cargados en MotherDuck.

## Fuente `raw`

Definida en [_sources.yml](_sources.yml), con freshness configurada sobre `_airbyte_extracted_at`.

| Tabla | Una fila es |
|---|---|
| `om_obtener_prediccion` | Una ciudad en una sync, con 168 horas de pronóstico en listas dentro de `hourly` |
| `neo_obtener_lista_asteroide` | Un asteroide en una sync, con su acercamiento dentro de la lista `close_approach_data` |

Las syncs son Append, así que la misma ciudad o el mismo asteroide aparece una vez por extracción.

`_airbyte_extracted_at` es un timestamp sin zona horaria y está en UTC (confirmado con una query).
Por eso se puede ignorar el warning `dbt9002` de `dbt freshness`, que avisa que asume UTC.

## Qué hace staging

- **Desanidar:** `hourly` (listas paralelas `time`, `temperature_2m`, `precipitation`, `cloud_cover`) y `close_approach_data`.
- **Castear:** en `close_approach_data`, `miss_distance` y `relative_velocity` llegan como texto. `close_approach_date_full` se convierte en timestamp UTC.
- **Renombrar:** nombres en español y en snake_case.
- **Una unidad por concepto, en el nombre de la columna:** de los JSON con varias unidades se toma una sola (km, km/h). Los nombres llevan la unidad, como `temperatura_celsius`, `precipitacion_mm` y `nubosidad_pct`.
- **Conservar `_airbyte_extracted_at`** como `fecha_extraccion`, porque distingue las versiones de un mismo pronóstico o acercamiento.

## Columnas descartadas

- `_airbyte_raw_id` y `_airbyte_meta`: control de Airbyte. Staging conserva `_airbyte_raw_id` como `id_registro_airbyte`, solo como clave técnica para los tests de unicidad; no llega al Star Schema.
- `generationtime_ms`.
- `timezone`, `timezone_abbreviation` y `utc_offset_seconds`: se piden en UTC y son constantes (GMT, 0).
- `neo_reference_id`: repite `id`.
- `orbiting_body`: siempre `Earth`.
- `close_approach_date` y `epoch_date_close_approach`: repiten el instante de `close_approach_date_full`.

## Test de unidades

[assert_om_hourly_units_esperadas](../../tests/assert_om_hourly_units_esperadas.sql) falla si `hourly_units` trae unidades distintas de `iso8601`, `°C`, `mm` y `%`. Detecta si Open-Meteo cambia de unidad; en ese caso, se normaliza en staging.
