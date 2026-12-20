-- Integridad del SCD tipo 2 de dim_asteroide (tarea 4). Devuelve los asteroides que
-- rompen alguna regla:
--   1. cada asteroide tiene exactamente una versión actual (es_actual);
--   2. la versión actual es la única con vigente_hasta = 9999-12-31;
--   3. cada versión cierra después de abrir (vigente_desde < vigente_hasta);
--   4. las versiones no se solapan ni dejan huecos: cada una cierra cuando abre la siguiente.
-- Si falla, un acercamiento podría no encontrar su versión vigente o encontrar dos.

with versiones as (

    select
        id_asteroide,
        vigente_desde,
        vigente_hasta,
        es_actual,
        lead(vigente_desde) over (
            partition by id_asteroide order by vigente_desde
        )                                                       as siguiente_desde

    from {{ ref('dim_asteroide') }}

),

errores as (

    select
        id_asteroide,
        'no tiene exactamente una version actual'               as error
    from versiones
    group by id_asteroide
    having count(*) filter (where es_actual) <> 1

    union all

    select
        id_asteroide,
        'es_actual no coincide con vigente_hasta = 9999-12-31'  as error
    from versiones
    where es_actual <> (vigente_hasta = timestamp '9999-12-31')

    union all

    select
        id_asteroide,
        'vigente_desde no es menor que vigente_hasta'           as error
    from versiones
    where vigente_desde >= vigente_hasta

    union all

    select
        id_asteroide,
        'la version no cierra cuando abre la siguiente'         as error
    from versiones
    where siguiente_desde is not null
      and vigente_hasta <> siguiente_desde

)

select * from errores
