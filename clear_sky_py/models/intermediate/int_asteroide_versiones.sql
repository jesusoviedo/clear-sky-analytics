-- Versiones SCD tipo 2 de cada asteroide (tarea 4, dim_asteroide): se abre una
-- versión nueva cada vez que NASA cambia algún atributo entre extracciones.

with extracciones as (

    select
        id_asteroide,
        nombre_asteroide,
        url_ficha_jpl,
        diametro_min_km,
        diametro_max_km,
        magnitud_absoluta_h,
        es_potencialmente_peligroso,
        es_monitoreado_sentry,
        fecha_extraccion

    from {{ ref('stg_nasa_neows__acercamiento_asteroide') }}

),

comparado as (

    select
        *,
        row(
            nombre_asteroide, url_ficha_jpl, diametro_min_km, diametro_max_km,
            magnitud_absoluta_h, es_potencialmente_peligroso, es_monitoreado_sentry
        ) is distinct from lag(row(
            nombre_asteroide, url_ficha_jpl, diametro_min_km, diametro_max_km,
            magnitud_absoluta_h, es_potencialmente_peligroso, es_monitoreado_sentry
        )) over (partition by id_asteroide order by fecha_extraccion)    as es_cambio

    from extracciones

),

versiones as (

    -- solo la primera extracción de cada versión
    select
        * exclude (es_cambio, fecha_extraccion),
        fecha_extraccion                                                  as vigente_desde

    from comparado
    where es_cambio

),

vigencia as (

    -- la versión se cierra con la fecha del cambio siguiente
    select
        *,
        coalesce(
            lead(vigente_desde) over (partition by id_asteroide order by vigente_desde),
            timestamp '9999-12-31'
        )                                                                 as vigente_hasta

    from versiones

)

select
    *,
    vigente_hasta = timestamp '9999-12-31'                                as es_actual

from vigencia
