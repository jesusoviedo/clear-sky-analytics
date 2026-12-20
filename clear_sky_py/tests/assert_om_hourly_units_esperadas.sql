-- Falla si Open-Meteo cambia la unidad de alguna lista de hourly.
-- Staging asume estas unidades en los nombres de columna (temperatura_celsius,
-- precipitacion_mm, nubosidad_pct); si cambian, hay que normalizar en staging.
select
    _airbyte_raw_id,
    hourly_units
from {{ source('raw', 'om_obtener_prediccion') }}
where json_extract_string(hourly_units, '$.time')           is distinct from 'iso8601'
   or json_extract_string(hourly_units, '$.temperature_2m') is distinct from '°C'
   or json_extract_string(hourly_units, '$.precipitation')  is distinct from 'mm'
   or json_extract_string(hourly_units, '$.cloud_cover')    is distinct from '%'
