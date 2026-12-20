-- Una fila por ciudad (tarea 4). id_ciudad = hash del nombre normalizado (minúsculas).

with ciudades as (

    select distinct
        ciudad,
        latitud,
        longitud,
        elevacion_m

    from {{ ref('stg_open_meteo__prediccion') }}

)

select
    md5(lower(ciudad))  as id_ciudad,
    ciudad,
    latitud,
    longitud,
    elevacion_m

from ciudades
