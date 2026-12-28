-- Pregunta: ¿en qué noches conviene salir a observar, y desde qué ciudad?
-- Grano: una fila por ciudad y noche (fecha_noche), con las horas despejadas de la ventana de
-- observación. Con FILTER, una noche totalmente nublada aparece con 0.
-- Solo noches completas: la ventana tiene 10 horas, y una noche con menos pronósticos (la última
-- del horizonte o un período sin cargas) parecería mala aunque el cielo pueda estar despejado.
-- Deduplicación: se usa la última extracción del pronóstico de cada ciudad y hora.
-- Filtros: ciudad (dim_ciudad.ciudad) y fecha (dim_fecha.fecha_noche), los dos opcionales. Las
-- dimensiones van sin alias porque los Field Filter de Metabase usan el nombre completo de la tabla.

WITH
  -- última versión del pronóstico de cada ciudad y hora
  pronostico_ult AS (
    SELECT
      id_ciudad,
      id_fecha,
      es_cielo_despejado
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
  dim_fecha.fecha_noche,
  dim_ciudad.ciudad,
  COUNT(*) FILTER (WHERE p.es_cielo_despejado) AS horas_despejadas
FROM
  pronostico_ult AS p
  INNER JOIN marts.dim_fecha ON p.id_fecha = dim_fecha.id_fecha
  INNER JOIN marts.dim_ciudad ON p.id_ciudad = dim_ciudad.id_ciudad
WHERE
  dim_fecha.es_ventana_observacion
  [[AND {{ciudad}}]]
  [[AND {{fecha}}]]
GROUP BY
  fecha_noche, ciudad
HAVING
  COUNT(*) = 10
ORDER BY
  fecha_noche, ciudad
