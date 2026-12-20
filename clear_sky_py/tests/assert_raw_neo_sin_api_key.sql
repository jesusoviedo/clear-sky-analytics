-- El análisis estático estricto de dbt v2 no reconoce esta expresión de DuckDB; se usa baseline.
{{ config(static_analysis='baseline') }}

-- Seguridad (tarea 3, query 2): ninguna fila cruda de NeoWs, convertida entera a texto,
-- contiene la API key de NASA. NeoWs la repetía dentro de links y sentry_data, que el
-- conector quita con Remove Fields. Si eso dejara de funcionar, la key quedaría en claro.
select
    _airbyte_raw_id
from {{ source('raw', 'neo_obtener_lista_asteroide') }} as t
where cast(t as varchar) ilike '%api_key%'
