-- SCD tipo 2 (tarea 4): una fila por versión de un asteroide.
-- sk_asteroide = hash(id_asteroide + vigente_desde), que nunca cambia.

select
    md5(id_asteroide || '|' || cast(vigente_desde as varchar))  as sk_asteroide,
    id_asteroide,
    nombre_asteroide,
    url_ficha_jpl,
    diametro_min_km,
    diametro_max_km,
    magnitud_absoluta_h,
    es_potencialmente_peligroso,
    es_monitoreado_sentry,
    vigente_desde,
    vigente_hasta,
    es_actual

from {{ ref('int_asteroide_versiones') }}
