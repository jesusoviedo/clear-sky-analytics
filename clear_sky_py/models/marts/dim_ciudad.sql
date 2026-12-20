-- Una fila por ciudad (tarea 4). id_ciudad = hash del nombre normalizado (minúsculas).
-- Toma las coordenadas y la elevación de la última extracción: si Open-Meteo las
-- ajustara entre extracciones, la ciudad sigue teniendo una sola fila.

with ciudades as (

    select
        ciudad,
        latitud,
        longitud,
        elevacion_m

    from {{ ref('stg_open_meteo__prediccion') }}
    qualify row_number() over (
        partition by lower(ciudad) order by fecha_extraccion desc
    ) = 1

)

select
    md5(lower(ciudad))  as id_ciudad,
    ciudad,
    latitud,
    longitud,
    elevacion_m

from ciudades
