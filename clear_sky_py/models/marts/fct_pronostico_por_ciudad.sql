-- Una fila = el pronóstico para una ciudad, en una hora, según una extracción (tarea 4).
-- Se guardan todas las extracciones; la deduplicación se hace en las consultas.

with pronostico as (

    select * from {{ ref('stg_open_meteo__prediccion') }}

)

select
    md5(lower(ciudad))                                      as id_ciudad,
    cast(strftime(fecha_hora_utc, '%Y%m%d%H') as bigint)    as id_fecha,
    fecha_extraccion,
    temperatura_celsius,
    precipitacion_mm,
    nubosidad_pct,

    -- regla centralizada: nubosidad <= 25 % (2 octas, "pocas nubes")
    nubosidad_pct <= 25                                     as es_cielo_despejado

from pronostico
