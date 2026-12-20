-- El join con la versión SCD 2 vigente en fecha_extraccion (tarea 4) no pierde ni
-- duplica acercamientos: el hecho tiene las mismas filas que staging.
with conteos as (

    select
        (select count(*) from {{ ref('stg_nasa_neows__acercamiento_asteroide') }})  as filas_staging,
        (select count(*) from {{ ref('fct_acercamiento_asteroide') }})              as filas_hecho

)

select * from conteos
where filas_staging <> filas_hecho
