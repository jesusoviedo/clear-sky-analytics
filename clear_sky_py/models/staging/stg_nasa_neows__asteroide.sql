with source as (

    select * from {{ source('raw', 'neo_obtener_lista_asteroide') }}

),

renombrado as (

    select
        _airbyte_raw_id                                             as id_registro_airbyte,
        id                                                          as id_asteroide,
        name                                                        as nombre_asteroide,
        nasa_jpl_url                                                as url_ficha_jpl,
        cast(absolute_magnitude_h as double)                        as magnitud_absoluta_h,
        is_potentially_hazardous_asteroid                           as es_potencialmente_peligroso,
        is_sentry_object                                            as es_monitoreado_sentry,

        -- una unidad (km) del diámetro y la lista de acercamientos
        cast(json_extract(estimated_diameter, '$.kilometers.estimated_diameter_min') as double) as diametro_min_km,
        cast(json_extract(estimated_diameter, '$.kilometers.estimated_diameter_max') as double) as diametro_max_km,
        cast(close_approach_data as json[])                         as acercamientos,

        _airbyte_extracted_at                                       as fecha_extraccion

    from source

),

desanidado as (

    -- una fila por acercamiento (en /feed hay uno por registro)
    select
        * exclude (acercamientos),
        unnest(acercamientos)                                       as acercamiento

    from renombrado

),

casteado as (

    -- distancias y velocidades llegan como texto; se toma una unidad (km, km/h)
    select
        id_registro_airbyte,
        id_asteroide,
        nombre_asteroide,
        url_ficha_jpl,
        magnitud_absoluta_h,
        es_potencialmente_peligroso,
        es_monitoreado_sentry,
        diametro_min_km,
        diametro_max_km,
        strptime(acercamiento ->> 'close_approach_date_full', '%Y-%b-%d %H:%M')          as fecha_hora_acercamiento_utc,
        cast(acercamiento -> 'miss_distance' ->> 'kilometers' as double)                 as distancia_minima_km,
        cast(acercamiento -> 'relative_velocity' ->> 'kilometers_per_hour' as double)    as velocidad_relativa_kmh,
        fecha_extraccion

    from desanidado

)

select * from casteado
