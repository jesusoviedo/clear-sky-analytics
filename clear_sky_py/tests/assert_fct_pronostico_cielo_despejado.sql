-- es_cielo_despejado respeta la regla de la tarea 4: nubosidad_pct <= 25 (2 octas).
select
    id_ciudad,
    id_fecha,
    fecha_extraccion,
    nubosidad_pct,
    es_cielo_despejado
from {{ ref('fct_pronostico_por_ciudad') }}
where es_cielo_despejado is distinct from (nubosidad_pct <= 25)
