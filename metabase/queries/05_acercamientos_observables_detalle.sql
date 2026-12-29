-- Pregunta: ¿qué acercamientos se podrían observar, cuándo y desde qué ciudad? Son los que caen
-- en la ventana de observación y con cielo despejado.
-- Grano: una fila por acercamiento y ciudad desde la que se podría observar, de la más reciente a
-- la más antigua.
-- distancias_lunares es la distancia mínima dividida por 384400 km, la distancia media entre la
-- Tierra y la Luna.
-- Deduplicación: se usa la última extracción. En los acercamientos la clave es id_asteroide +
-- id_fecha (la hora UTC) y en el pronóstico, ciudad + hora.
-- Filtros: ciudad (dim_ciudad.ciudad) y fecha (dim_fecha.fecha_noche), los dos opcionales. Sin
-- fecha, incluye las noches pasadas. Las dimensiones van sin alias porque los Field Filter de
-- Metabase usan el nombre completo de la tabla.

WITH
  -- última versión de cada acercamiento
  acercamientos_ult AS (
    SELECT
      d.id_asteroide,
      a.id_fecha,
      d.nombre_asteroide,
      d.url_ficha_jpl,
      d.diametro_max_km,
      d.es_potencialmente_peligroso,
      a.distancia_minima_km,
      a.velocidad_relativa_kmh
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
  ),
  -- última versión del pronóstico de cada ciudad y hora
  pronostico_ult AS (
    SELECT
      id_ciudad,
      id_fecha,
      es_cielo_despejado,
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
  dim_fecha.fecha_noche,
  dim_fecha.fecha_hora_local,
  dim_ciudad.ciudad,
  p.nubosidad_pct,
  a.nombre_asteroide,
  a.url_ficha_jpl,
  ROUND(a.diametro_max_km, 2) AS diametro_max_km,
  CASE
    WHEN a.es_potencialmente_peligroso THEN 'Sí'
    ELSE 'No'
  END AS potencialmente_peligroso,
  ROUND(a.distancia_minima_km, 2) AS distancia_minima_km,
  ROUND(a.velocidad_relativa_kmh, 2) AS velocidad_relativa_kmh,
  ROUND(a.distancia_minima_km / 384400, 2) AS distancias_lunares
FROM
  acercamientos_ult AS a
  INNER JOIN pronostico_ult AS p ON a.id_fecha = p.id_fecha
  INNER JOIN marts.dim_fecha ON a.id_fecha = dim_fecha.id_fecha
  INNER JOIN marts.dim_ciudad ON p.id_ciudad = dim_ciudad.id_ciudad
WHERE
  dim_fecha.es_ventana_observacion
  AND p.es_cielo_despejado
  [[AND {{ciudad}}]]
  [[AND {{fecha}}]]
ORDER BY
  fecha_hora_local DESC,
  distancia_minima_km
