with source as (

    select * from {{ source('raw', 'om_obtener_prediccion') }}

),

renombrado as (

    select
        _airbyte_raw_id                                             as id_registro_airbyte,
        city                                                        as ciudad,
        cast(latitude as double)                                    as latitud,
        cast(longitude as double)                                   as longitud,
        cast(elevation as double)                                   as elevacion_m,

        -- listas tipadas de 168 posiciones
        cast(json_extract(hourly, '$.time') as varchar[])           as horas_utc_texto,
        cast(json_extract(hourly, '$.temperature_2m') as double[])  as temperaturas_celsius,
        cast(json_extract(hourly, '$.precipitation') as double[])   as precipitaciones_mm,
        cast(json_extract(hourly, '$.cloud_cover') as double[])     as nubosidades_pct,

        _airbyte_extracted_at                                       as fecha_extraccion

    from source

),

desanidado as (

    -- una fila por hora: los unnest del mismo select recorren las listas en paralelo
    select
        id_registro_airbyte,
        ciudad,
        latitud,
        longitud,
        elevacion_m,
        cast(unnest(horas_utc_texto) as timestamp)                  as fecha_hora_utc,
        unnest(temperaturas_celsius)                                as temperatura_celsius,
        unnest(precipitaciones_mm)                                  as precipitacion_mm,
        unnest(nubosidades_pct)                                     as nubosidad_pct,
        fecha_extraccion

    from renombrado

)

select * from desanidado
