-- Horas UTC distintas con pronóstico. Es la base de dim_fecha (tarea 4):
-- una fila por hora UTC.

with horas as (

    select distinct
        fecha_hora_utc

    from {{ ref('stg_open_meteo__prediccion') }}

)

select * from horas
