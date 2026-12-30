# Documentación

Esta carpeta reúne el material visual del repositorio y la evidencia de las corridas. Las imágenes están en `img/`: las de dbt y MotherDuck se muestran en el [README de clear_sky_py](../clear_sky_py/README.md#capturas), las de Airbyte y Prefect, en el [README de orchestration](../orchestration/README.md), y las del dashboard, en el [README de metabase](../metabase/README.md#capturas). [t7_metabase_dashboard_filtros.pdf](t7_metabase_dashboard_filtros.pdf) es el dashboard de Metabase exportado con otros valores en los filtros, y [dbt_build.txt](dbt_build.txt) guarda la salida completa de `dbt build`: 64 de 64 nodos con éxito.

| Imagen | Qué muestra |
|---|---|
| [portada.svg](img/portada.svg) | Ilustración original de la portada: un asteroide cruza un cielo nocturno sobre una ciudad. |
| [flujo_datos.svg](img/flujo_datos.svg) | Diagrama de cómo viaja el dato, de las dos fuentes al dashboard, en el README principal. |
| [t5_6_dag_neows.png](img/t5_6_dag_neows.png) | El DAG de dbt docs para NASA NeoWs, de la tabla raw a los marts (tarea 5, punto 6). |
| [t5_6_dag_open_meteo.png](img/t5_6_dag_open_meteo.png) | El DAG de dbt docs para Open-Meteo, de la tabla raw a los marts (tarea 5, punto 6). |
| [t6_6_fct_acercamiento_general.png](img/t6_6_fct_acercamiento_general.png) | La documentación de `fct_acercamiento_asteroide`: descripción, linaje y tests (tarea 6, punto 6). |
| [t6_6_fct_acercamiento_columnas.png](img/t6_6_fct_acercamiento_columnas.png) | Las columnas documentadas de `fct_acercamiento_asteroide`, con su tipo (tarea 6, punto 6). |
| [t7_airbyte_application.png](img/t7_airbyte_application.png) | La página Applications de Airbyte, de donde salen las credenciales de la API. |
| [t7_airbyte_connections_manual.png](img/t7_airbyte_connections_manual.png) | Las connections de NASA NeoWs y Open-Meteo en modo Manual: los horarios los maneja Prefect. |
| [t7_airbyte_timeline_neows.png](img/t7_airbyte_timeline_neows.png) | El sync de NASA NeoWs de las 07:00, disparado por Prefect y terminado con éxito. |
| [t7_airbyte_timeline_open_meteo.png](img/t7_airbyte_timeline_open_meteo.png) | Los syncs de Open-Meteo, uno por hora, disparados por Prefect y terminados con éxito. |
| [t7_env.png](img/t7_env.png) | El `.env` con todas las variables del pipeline y los valores sensibles tapados. |
| [t7_metabase_dashboard_1.png](img/t7_metabase_dashboard_1.png) | La parte superior del dashboard de Metabase: acercamientos observables, peligrosidad y nubosidad por hora (tarea 7, punto 5). |
| [t7_metabase_dashboard_2.png](img/t7_metabase_dashboard_2.png) | La parte inferior: horas despejadas por noche y detalle de los acercamientos (tarea 7, punto 5). |
| [t7_metabase_dashboard_3.png](img/t7_metabase_dashboard_3.png) | La tarjeta de texto del dashboard, con las definiciones para leerlo. |
| [t7_motherduck_schemas.png](img/t7_motherduck_schemas.png) | Las tablas y vistas de cada schema en MotherDuck, con los nueve modelos de dbt (tarea 7, punto 2). |
| [t7_prefect_dashboard.png](img/t7_prefect_dashboard.png) | El dashboard de Prefect, antes de la prueba de fallo: 20 corridas en el día y 0 fallidas. |
| [t7_prefect_deployments.png](img/t7_prefect_deployments.png) | Los dos deployments de Prefect activos, con sus horarios y la actividad de cada uno. |
| [t7_prefect_flow_run.png](img/t7_prefect_flow_run.png) | Una corrida completa: sync, espera y `dbt build`. |
| [t7_prefect_flows.png](img/t7_prefect_flows.png) | `actualizar-fuente`, el flow de este proyecto, con sus 2 deployments. |
| [t7_prefect_logs_dbt.png](img/t7_prefect_logs_dbt.png) | El final de los logs de esa corrida: `dbt build` con 64 de 64 nodos con éxito. |
| [t7_prefect_run_fallido.png](img/t7_prefect_run_fallido.png) | Una corrida fallida a propósito: se canceló el sync en Airbyte y `dbt build` no se ejecutó. |
| [t7_prefect_runs.png](img/t7_prefect_runs.png) | Las corridas del último día, todas completas, y las próximas ya programadas. |
| [t7_prefect_serve.png](img/t7_prefect_serve.png) | Las dos terminales: el servidor de Prefect y `pipeline.py` atendiendo los deployments. |
