-- Pregunta: ¿cuántos acercamientos caen en la ventana de observación cada noche, y cuántos de ellos
-- son potencialmente peligrosos?
-- Grano: una fila por noche (fecha_noche) y peligrosidad. No mira el clima, así que incluye
-- acercamientos con el cielo cubierto: no son los "observables".
-- La noche más lejana puede sumar acercamientos con la siguiente carga, porque NeoWs trae días UTC
-- y la noche cruza la medianoche UTC.
-- Deduplicación: se usa la última extracción. La clave es id_asteroide + id_fecha (la hora UTC).
-- La peligrosidad sale de la versión del asteroide de esa extracción.
-- Filtros: fecha (dim_fecha.fecha_noche), opcional. No hay filtro de ciudad, porque un
-- acercamiento no depende de ella. La dimensión va sin alias porque los Field Filter de Metabase
-- usan el nombre completo de la tabla.

WITH
  -- última versión de cada acercamiento
  acercamientos_ult AS (
    SELECT
      d.id_asteroide,
      a.id_fecha,
      d.es_potencialmente_peligroso
    FROM
      marts.fct_acercamiento_asteroide AS a
      INNER JOIN marts.dim_asteroide AS d ON a.sk_asteroide = d.sk_asteroide
    QUALIFY
      ROW_NUMBER() OVER (
        PARTITION BY
          d.id_asteroide,
          a.id_fecha
        ORDER BY
          a.fecha_extraccion DESC
      ) = 1
  )
SELECT
  dim_fecha.fecha_noche,
  CASE
    WHEN a.es_potencialmente_peligroso THEN 'Potencialmente peligroso'
    ELSE 'No peligroso'
  END AS peligrosidad,
  COUNT(*) AS acercamientos
FROM
  acercamientos_ult AS a
  INNER JOIN marts.dim_fecha ON a.id_fecha = dim_fecha.id_fecha
WHERE
  dim_fecha.es_ventana_observacion
  [[AND {{fecha}}]]
GROUP BY
  fecha_noche,
  peligrosidad
ORDER BY
  fecha_noche,
  peligrosidad
