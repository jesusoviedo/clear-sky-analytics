-- Dimensión conformada (tarea 4): una fila por hora UTC. La comparten los dos hechos
-- y permite cruzarlos (drill-across). Hora local de Paraguay = UTC−3.

with horas as (

    select
        fecha_hora_utc,
        fecha_hora_utc - interval 3 hour                        as fecha_hora_local

    from {{ ref('int_horas_utc') }}

)

select
    cast(strftime(fecha_hora_utc, '%Y%m%d%H') as bigint)        as id_fecha,
    cast(fecha_hora_utc as date)                                as fecha_utc,
    hour(fecha_hora_utc)                                        as hora_utc,
    fecha_hora_local,

    -- ventana de observación: hora local entera >= 20 o <= 5 (las 05:00 entra, las 06:00 no)
    hour(fecha_hora_local) >= 20 or hour(fecha_hora_local) <= 5 as es_ventana_observacion,

    -- la madrugada pertenece a la noche anterior
    case
        when hour(fecha_hora_local) < 12
            then cast(fecha_hora_local as date) - interval 1 day
        else cast(fecha_hora_local as date)
    end::date                                                   as fecha_noche

from horas
