-- Pregunta: ¿cuántos acercamientos en las noches del rango elegido se podrían observar desde al
-- menos una ciudad? Son los que caen en la ventana de observación y con cielo despejado.
-- Grano: un único número. Un acercamiento observable desde las dos ciudades cuenta una sola vez.
-- Deduplicación: se usa la última extracción. En los acercamientos la clave es asteroide + día UTC,
-- porque un asteroide tiene a lo sumo un acercamiento por día: si NASA corrige la hora, la versión
-- vieja se descarta. En el pronóstico la clave es ciudad + hora.
-- Filtros: ciudad (dim_ciudad.ciudad) y fecha (dim_fecha.fecha_noche, que no parte la noche en dos
-- como la fecha UTC). Las dimensiones van sin alias porque los Field Filter de Metabase usan el
-- nombre completo de la tabla.

WITH
  -- última versión de cada acercamiento
  acercamientos_ult AS (
    SELECT
      d.id_asteroide,
      a.id_fecha,
      a.fecha_hora_acercamiento_utc
    FROM
      marts.fct_acercamiento_asteroide AS a
      INNER JOIN marts.dim_asteroide AS d ON a.sk_asteroide = d.sk_asteroide
    QUALIFY
      ROW_NUMBER() OVER (
        PARTITION BY
          d.id_asteroide,
          CAST(a.fecha_hora_acercamiento_utc AS DATE)
        ORDER BY
          a.fecha_extraccion DESC
      ) = 1
  ),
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
  COUNT(DISTINCT (a.id_asteroide, a.id_fecha)) AS acercamientos_observables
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
