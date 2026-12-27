-- Pregunta del caso de uso: ¿qué acercamientos de los próximos 7 días caen en la ventana de
-- observación, con cielo despejado, y desde qué ciudad?
-- Una fila = un acercamiento × una ciudad desde la que se podría observar.

with acercamientos_ult as (

    -- última versión de cada acercamiento, por la clave natural: estable entre versiones SCD 2
    select a.*
    from {{ ref('fct_acercamiento_asteroide') }} as a
    inner join {{ ref('dim_asteroide') }} as d
        on a.sk_asteroide = d.sk_asteroide
    qualify row_number() over (
        partition by d.id_asteroide, a.id_fecha
        order by a.fecha_extraccion desc
    ) = 1

),

pronostico_ult as (

    -- última versión del pronóstico de cada ciudad y hora
    select *
    from {{ ref('fct_pronostico_por_ciudad') }}
    qualify row_number() over (
        partition by id_ciudad, id_fecha
        order by fecha_extraccion desc
    ) = 1

)

select
    d.nombre_asteroide,
    d.diametro_min_km,
    d.diametro_max_km,
    d.magnitud_absoluta_h,
    d.es_potencialmente_peligroso,
    f.fecha_hora_local,
    f.fecha_noche,
    a.distancia_minima_km,
    a.velocidad_relativa_kmh,
    c.ciudad,
    p.nubosidad_pct,
    p.temperatura_celsius,
    p.precipitacion_mm

from acercamientos_ult as a
inner join {{ ref('dim_asteroide') }} as d
    on a.sk_asteroide = d.sk_asteroide
inner join {{ ref('dim_fecha') }} as f
    on a.id_fecha = f.id_fecha
inner join pronostico_ult as p
    on a.id_fecha = p.id_fecha
inner join {{ ref('dim_ciudad') }} as c
    on p.id_ciudad = c.id_ciudad
where f.es_ventana_observacion
  and p.es_cielo_despejado
  and a.fecha_hora_acercamiento_utc between (now() at time zone 'UTC')
                                        and (now() at time zone 'UTC') + interval 7 day
order by a.id_fecha, c.ciudad
