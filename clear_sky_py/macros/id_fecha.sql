{#
    Clave de dim_fecha (tarea 4): la hora UTC con formato AAAAMMDDHH, calculada
    directamente del timestamp. Los minutos se descartan, así que un acercamiento a las
    00:10 UTC del 7/12 da 2026120700. La usan dim_fecha y los dos hechos, para que la
    regla viva en un solo lugar.
#}
{% macro id_fecha(columna_timestamp) -%}
    cast(strftime({{ columna_timestamp }}, '%Y%m%d%H') as bigint)
{%- endmacro %}
