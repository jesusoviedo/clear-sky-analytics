# Dashboard con Metabase

Acá termina el recorrido: Metabase lee los marts que construye dbt y los muestra en un dashboard. De dónde salen esos datos está en el [README principal](../README.md#cómo-viaja-el-dato).

Metabase no se conecta a DuckDB ni a MotherDuck por sí solo. Por eso [docker-compose.yml](docker-compose.yml) usa la imagen de MotherDuck, que ya trae el [driver de DuckDB](https://github.com/motherduckdb/metabase_duckdb_driver).

La versión está fija en `0.65.10-duckdb2.0.1.0`: Metabase 0.65.10 con el driver 2.0.1.0. Para actualizar, se cambia ese tag en `docker-compose.yml` y se vuelve a correr `docker compose up -d`.

## Levantar y bajar

Hace falta Docker en marcha. Desde esta carpeta:

```bash
# levanta Metabase en segundo plano; la primera vez descarga la imagen
docker compose up -d
# lo baja sin borrar los datos
docker compose down
```

La interfaz queda en http://localhost:3000. La primera vez pide crear el usuario administrador.

Desde la raíz del repositorio también se puede usar `make levantar-metabase`. El healthcheck de `docker-compose.yml` consulta `/api/health`, así que `docker ps` muestra el contenedor como `healthy` cuando Metabase ya responde. Los demás comandos están en el [README de orchestration](../orchestration/README.md#levantar-y-verificar-los-servicios).

Los usuarios, las preguntas y los dashboards se guardan en el volumen `metabase-data`, así que sobreviven a un `down`. Con `docker compose down -v` se borran.

## Conectar a MotherDuck

En la configuración de administrador, se agrega una base de datos con estos valores:

| Campo | Valor |
|---|---|
| Database type | `DuckDB` |
| Display name | `Clear Sky DWH` |
| Database file | `md:clear_sky_py` |
| Motherduck Token | Un token de MotherDuck, solo en este campo |
| Use DuckDB old_implicit_casting option | Activado (ya viene así) |

El token se escribe solo en la interfaz de Metabase: no va en `docker-compose.yml` ni en la ruta de la base.

## Qué tablas usar

Solo las del schema `marts`, que ya están tipadas, documentadas y probadas:

| Tabla | Qué tiene |
|---|---|
| `dim_ciudad` | Las ciudades del pronóstico |
| `dim_fecha` | Una fila por hora, con la hora local y si está en la ventana de observación |
| `dim_asteroide` | Los asteroides, con sus versiones |
| `fct_pronostico_por_ciudad` | El pronóstico por ciudad y hora |
| `fct_acercamiento_asteroide` | Los acercamientos a la Tierra |

Los dos hechos guardan todas las extracciones, así que cada consulta tiene que quedarse con la última. En el dashboard se hace así:

- **Pronóstico:** la última `fecha_extraccion` por ciudad y hora.
- **Acercamientos:** la última `fecha_extraccion` por `id_asteroide` e `id_fecha` (la hora UTC). Si NASA corrige la hora de un acercamiento, puede aparecer dos veces; ver las [limitaciones de marts](../clear_sky_py/models/marts/README.md#limitaciones).

Qué significan la ventana de observación, el cielo despejado y la noche está en el [README de marts](../clear_sky_py/models/marts/README.md#reglas-de-negocio).

## Dashboard

El dashboard **Observación de asteroides** tiene 5 visualizaciones, 2 filtros y una tarjeta de texto con las definiciones para leerlo. El SQL de cada visualización se guarda en [queries/](queries/README.md).

En Metabase, las preguntas y el dashboard están en la colección **Clear Sky Analytics**, dentro de «Nuestros análisis». Así quedan juntos y separados de los ejemplos que trae Metabase.

| Visualización | Tipo de gráfico | Qué responde | Consulta |
|---|---|---|---|
| Acercamientos observables | Número | Cuántos acercamientos en las noches del rango elegido se podrían observar desde al menos una ciudad: caen en la ventana de observación y con cielo despejado, según el último pronóstico | [01_acercamientos_observables.sql](queries/01_acercamientos_observables.sql) |
| Nubosidad por hora | Línea | Cómo evoluciona la nubosidad en cada ciudad, hora por hora, según el último pronóstico | [02_nubosidad_por_hora.sql](queries/02_nubosidad_por_hora.sql) |
| Horas despejadas por noche | Barras, agrupadas por ciudad | En qué noches conviene observar y desde dónde: horas despejadas dentro de la ventana de observación, según el último pronóstico. Solo muestra las noches con las 10 horas pronosticadas | [03_horas_despejadas_por_noche.sql](queries/03_horas_despejadas_por_noche.sql) |
| Acercamientos por peligrosidad | Barras apiladas por peligrosidad | Cuántos acercamientos caen en la ventana de observación cada noche y cuántos son potencialmente peligrosos. No mira el clima | [04_acercamientos_por_peligrosidad.sql](queries/04_acercamientos_por_peligrosidad.sql) |
| Acercamientos observables (detalle) | Tabla | Qué asteroides se podrían observar, cuándo y desde qué ciudad, con la nubosidad, el tamaño, la distancia (en km y en distancias lunares), la velocidad y si son potencialmente peligrosos | [05_acercamientos_observables_detalle.sql](queries/05_acercamientos_observables_detalle.sql) |

| Filtro | Campo | A qué visualizaciones se aplica |
|---|---|---|
| Ciudad (`{{ciudad}}`) | `dim_ciudad.ciudad` | Acercamientos observables, Nubosidad por hora, Horas despejadas por noche y Acercamientos observables (detalle) |
| Noche (`{{fecha}}`) | `dim_fecha.fecha_noche` | Acercamientos observables, Nubosidad por hora, Horas despejadas por noche, Acercamientos por peligrosidad y Acercamientos observables (detalle) |

En Metabase, las dos variables se definen como Field Filter y apuntan a esas columnas. La fecha es la de la noche: la madrugada cuenta como parte de la noche anterior. Los dos filtros son opcionales: sin fecha, se toman todas las noches guardadas, también las pasadas.

## Capturas

Son del 29 de diciembre de 2026, con las dos ciudades y el filtro **Noche** en «Próximos 3 días o hoy».

La parte de arriba muestra cuántos acercamientos se pueden observar, cuántos caen de noche según su peligrosidad y cómo evoluciona la nubosidad, con la línea del 25 % que marca el cielo despejado:

![Dashboard Observación de asteroides: número de acercamientos observables, barras por peligrosidad y nubosidad por hora](../docs/img/t7_metabase_dashboard_1.png)

Abajo están las horas despejadas de cada noche por ciudad y el detalle de los acercamientos observables. La tabla se desplaza en horizontal para ver el resto de las columnas:

![Dashboard Observación de asteroides: horas despejadas por noche y tabla con el detalle de los acercamientos](../docs/img/t7_metabase_dashboard_2.png)

Al final, una tarjeta de texto explica cómo leer los números:

![Tarjeta «Cómo leer este dashboard», con las definiciones de cielo despejado, ventana de observación, noche, observable y peligrosidad](../docs/img/t7_metabase_dashboard_3.png)

### Los filtros en acción

[t7_metabase_dashboard_filtros.pdf](../docs/t7_metabase_dashboard_filtros.pdf) es el mismo dashboard, exportado el 29 de diciembre de 2026 con **Ciudad** en `Asuncion` y **Noche** en «Próximos 2 días o hoy». Comparado con las capturas:

| Visualización | Dos ciudades, 3 días | Asunción, 2 días |
|---|---|---|
| Acercamientos observables | 7 | 2 |
| Filas de la tabla de detalle | 12 | 2 |
| Noches en los gráficos de barras | 29/12 a 1/1 | 29/12 a 31/12 |
| Ciudades en la nubosidad y las horas despejadas | Asunción y Encarnación | Asunción |

«Acercamientos por peligrosidad» responde solo al filtro de noche: un acercamiento no depende de la ciudad.
