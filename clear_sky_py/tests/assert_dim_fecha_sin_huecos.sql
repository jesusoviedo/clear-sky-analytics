-- dim_fecha es una serie continua de horas, sin huecos: tiene tantas filas como horas
-- hay entre la primera y la última. Protege la cobertura de los acercamientos del día 8
-- de NeoWs y de los períodos sin syncs.
with resumen as (

    select
        count(*)                                                          as horas,
        datediff('hour', min(fecha_hora_local), max(fecha_hora_local)) + 1  as horas_esperadas
    from {{ ref('dim_fecha') }}

)

select * from resumen
where horas <> horas_esperadas
