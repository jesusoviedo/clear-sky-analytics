-- dim_fecha reproduce la tabla 3 de la tarea 4: ventana de observación (hora local
-- >= 20 o <= 5; las 05:00 entra y las 06:00 no) y fecha_noche (la madrugada pertenece a
-- la noche anterior). Devuelve las filas esperadas que faltan o no coinciden.

with esperado as (

    select * from (values
        (2026120618, timestamp '2026-12-06 15:00', false, date '2026-12-06'),
        (2026120623, timestamp '2026-12-06 20:00', true,  date '2026-12-06'),
        (2026120703, timestamp '2026-12-07 00:00', true,  date '2026-12-06'),
        (2026120708, timestamp '2026-12-07 05:00', true,  date '2026-12-06'),
        (2026120709, timestamp '2026-12-07 06:00', false, date '2026-12-06')
    ) as t (id_fecha, fecha_hora_local, es_ventana_observacion, fecha_noche)

)

select
    e.*
from esperado as e
left join {{ ref('dim_fecha') }} as f
    on e.id_fecha = f.id_fecha
where f.id_fecha is null
   or f.fecha_hora_local       is distinct from e.fecha_hora_local
   or f.es_ventana_observacion is distinct from e.es_ventana_observacion
   or f.fecha_noche            is distinct from e.fecha_noche
