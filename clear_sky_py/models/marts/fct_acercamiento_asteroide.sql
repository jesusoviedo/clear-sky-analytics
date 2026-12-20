-- Una fila = un acercamiento de un asteroide a la Tierra, según una extracción (tarea 4).
-- Cada acercamiento apunta a la versión del asteroide vigente en su fecha_extraccion.
-- Se guardan todas las extracciones; la deduplicación se hace en las consultas.

with acercamientos as (

    select * from {{ ref('stg_nasa_neows__acercamiento_asteroide') }}

),

asteroides as (

    select * from {{ ref('dim_asteroide') }}

)

select
    ast.sk_asteroide,
    cast(strftime(acc.fecha_hora_acercamiento_utc, '%Y%m%d%H') as bigint)  as id_fecha,
    acc.fecha_hora_acercamiento_utc,
    acc.fecha_extraccion,
    acc.distancia_minima_km,
    acc.velocidad_relativa_kmh

from acercamientos as acc
inner join asteroides as ast
    on  acc.id_asteroide = ast.id_asteroide
    and acc.fecha_extraccion >= ast.vigente_desde
    and acc.fecha_extraccion <  ast.vigente_hasta
