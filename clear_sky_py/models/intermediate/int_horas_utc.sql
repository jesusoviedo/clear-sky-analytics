-- El análisis estático estricto de dbt v2 no reconoce esta expresión de DuckDB; se usa baseline.
{{ config(static_analysis='baseline') }}

-- Serie continua de horas UTC, base de dim_fecha (tarea 4: una fila por hora UTC).
-- Cubre las dos fuentes: Open-Meteo trae 7 días y NeoWs 8 (tarea 3), así que los
-- acercamientos del día 8 también tienen su hora. Al ser continua, no deja huecos
-- cuando no hubo syncs.

with horas_fuentes as (

    select fecha_hora_utc
    from {{ ref('stg_open_meteo__prediccion') }}

    union all

    select date_trunc('hour', fecha_hora_acercamiento_utc) as fecha_hora_utc
    from {{ ref('stg_nasa_neows__acercamiento_asteroide') }}

),

limites as (

    select
        min(fecha_hora_utc) as min_hora,
        max(fecha_hora_utc) as max_hora

    from horas_fuentes

),

serie as (

    select unnest(range(min_hora, max_hora + interval 1 hour, interval 1 hour)) as fecha_hora_utc
    from limites

)

select * from serie
