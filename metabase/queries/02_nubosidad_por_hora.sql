-- Pregunta: ¿cómo evoluciona la nubosidad, hora por hora, en cada ciudad?
-- Grano: una fila por ciudad y hora, en hora local de Paraguay. Incluye todas las horas del día,
-- no solo las de la ventana de observación.
-- Deduplicación: se usa la última extracción del pronóstico de cada ciudad y hora.
-- Filtros: ciudad (dim_ciudad.ciudad) y fecha (dim_fecha.fecha_noche), los dos opcionales. El 1 = 1
-- permite omitir cualquiera de ellos. Las dimensiones van sin alias porque los Field Filter de
-- Metabase usan el nombre completo de la tabla.

WITH
  -- última versión del pronóstico de cada ciudad y hora
  pronostico_ult AS (
    SELECT
      id_ciudad,
      id_fecha,
      nubosidad_pct
    FROM
      marts.fct_pronostico_por_ciudad
    QUALIFY
      ROW_NUMBER() OVER (
        PARTITION BY
          id_ciudad,
          id_fecha
        ORDER BY
          fecha_extraccion DESC
      ) = 1
  )
SELECT
  dim_fecha.fecha_hora_local,
  dim_ciudad.ciudad,
  p.nubosidad_pct
FROM
  pronostico_ult AS p
  INNER JOIN marts.dim_fecha ON p.id_fecha = dim_fecha.id_fecha
  INNER JOIN marts.dim_ciudad ON p.id_ciudad = dim_ciudad.id_ciudad
WHERE
  1 = 1
  [[AND {{ciudad}}]]
  [[AND {{fecha}}]]
ORDER BY
  fecha_hora_local
