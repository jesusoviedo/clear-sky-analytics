-- El desanidado de hourly no pierde ni duplica horas: cada registro de Airbyte de
-- Open-Meteo trae 168 horas de pronóstico (tarea 3: "4 filas serán 672 al desanidar").
select
    id_registro_airbyte,
    count(*)                        as horas,
    count(distinct fecha_hora_utc)  as horas_distintas
from {{ ref('stg_open_meteo__prediccion') }}
group by id_registro_airbyte
having count(*) <> 168
    or count(distinct fecha_hora_utc) <> 168
