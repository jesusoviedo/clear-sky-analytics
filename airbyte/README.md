# Extracción y carga con Airbyte

Acá empieza el dato: Airbyte lee Open-Meteo y NASA NeoWs y guarda las respuestas en MotherDuck, sin transformarlas. Todo se configura en su interfaz, así que esta carpeta solo tiene documentación. Qué trae cada fuente y qué pasa después está en el [README principal](../README.md#cómo-viaja-el-dato).

## Instalar con abctl

Hace falta Docker en marcha y, según la [guía oficial](https://docs.airbyte.com/platform/using-airbyte/getting-started/oss-quickstart), 8 GB de memoria y 4 CPU.

El recurso principal para instalarlo en WSL, paso a paso, es este post: **[Instalar Airbyte en WSL](https://medium.com/@j92riquelme/instalar-airbyte-en-wsl-3f2f496188dc)**. Los comandos mínimos son:

```bash
curl -LsfS https://get.airbyte.com | bash -   # instala abctl (Linux y macOS)
abctl local install                           # instala Airbyte; con menos de 4 CPU, agregar --low-resource-mode
abctl local credentials                       # muestra el email y la contraseña para entrar
abctl local status                            # verifica que esté corriendo
```

La interfaz queda en http://localhost:8000.

## Fuentes

Son dos conectores propios, hechos en el **Connector Builder**. Para recrearlos, en *Builder* se crea un conector por fuente con esta configuración:

| | API-Open-Meteo | API-NASA (NeoWs) |
|---|---|---|
| Stream | `obtener_prediccion` | `obtener_lista_asteroide` |
| Endpoint | `https://api.open-meteo.com/v1/forecast` | `https://api.nasa.gov/neo/rest/v1/feed` |
| Autenticación | Ninguna | API key como query param `api_key` |
| Parámetros | `hourly`, y `latitude` y `longitude` de cada ciudad | `start_date` = hoy en UTC y `end_date` = hoy + 7 días |
| Record selector | Vacío: un registro por ciudad | `near_earth_objects`, `*`, `*`: un registro por asteroide |
| Partition router | *List Partition Router* sobre el input `cities` | No |
| Transformaciones | *Add Fields*: `city` | *Remove Fields*: `links` y `sentry_data` |

El *Remove Fields* de NeoWs es importante: la API repite la key dentro de esos dos campos y, si no se quitan, queda guardada en MotherDuck.

Después de publicar cada conector, se crea su fuente en *Sources* con estos valores:

- **API-Open-Meteo:** `hourly` = `temperature_2m,precipitation,cloud_cover`, y en `cities` un objeto por ciudad:

  | `city` | `latitude` | `longitude` |
  |---|---|---|
  | `Asuncion` | -25.2865 | -57.647 |
  | `Encarnacion` | -27.3306 | -55.8667 |

  Los nombres van sin tilde, porque los tests de dbt esperan esos valores.
- **API-NASA:** la API key, que se pide gratis en [api.nasa.gov](https://api.nasa.gov/) y se escribe solo en la interfaz de Airbyte.

## Destino

El conector no crea la base, así que primero hay que crearla en MotherDuck con `CREATE DATABASE clear_sky_py;`. Después, en *Destinations → MotherDuck*:

| Campo | Valor |
|---|---|
| Nombre | `MotherDuck - clear_sky_py` |
| MotherDuck Access Token | Un token de tipo Read/Write |
| Destination DB | `md:clear_sky_py` |
| Schema Name | `raw` |

El token se escribe solo en la interfaz de Airbyte. Conviene crear uno propio, distinto del `MOTHERDUCK_TOKEN` que usa dbt, para poder revocarlo sin afectar al resto.

## Connections

| | Open-Meteo → MotherDuck - clear_sky_py | NASA NeoWs → MotherDuck - clear_sky_py |
|---|---|---|
| Sync mode | Full Refresh \| Append, sin clave primaria | Full Refresh \| Append, sin clave primaria |
| Namespace | El del destino (`raw`) | El del destino (`raw`) |
| Prefijo | `om_` | `neo_` |
| Schedule | Manual | Manual |

El schedule va en *Manual* porque los syncs los dispara Prefect; los horarios están en el [README de orchestration](../orchestration/README.md#horarios).

Prefect identifica cada connection por su id. Está en la URL al abrirla en Airbyte, `.../connections/<id>/status`, y se copia en el `.env` como `AIRBYTE_CONN_OPEN_METEO` o `AIRBYTE_CONN_NEOWS`.

Para comprobar la carga, un sync de Open-Meteo agrega 2 filas, una por ciudad, y uno de NeoWs, una por asteroide de la semana.

## Application para la API

Prefect usa la API de Airbyte con las credenciales de una *Application*, que está en la configuración de la cuenta del usuario. El client ID va en `AIRBYTE_CLIENT_ID` y el client secret, en `AIRBYTE_CLIENT_SECRET`. El resto de las variables y las capturas están en la [configuración de orchestration](../orchestration/README.md#configuración).

## Problemas conocidos

| Qué pasa | Causa | Qué hacer |
|---|---|---|
| El test del destino da `no database/share named clear_sky_py found` | La base no existe en MotherDuck | Crearla con `CREATE DATABASE clear_sky_py;` y repetir el test |
| Al crear la connection de Open-Meteo aparece `No catalog found in source discovery output` | La fuente no tiene cargado el campo `cities` | Editar la fuente, cargar las ciudades y volver a probar |
| En el Builder, las ciudades de prueba se parten en una etiqueta por cada coma | El formulario del tipo *Array* solo maneja textos | Cargar los valores de prueba desde el modo YAML |
| NeoWs llega como un solo registro con todos los asteroides | Los asteroides vienen agrupados bajo claves que son fechas | Usar los comodines del record selector: `near_earth_objects`, `*`, `*` |
| Falla el test `assert_raw_neo_sin_api_key` de dbt | La API key de NASA quedó dentro de los registros | Revisar el *Remove Fields* de `links` y `sentry_data`, y cambiar la key |
| El sync termina en `succeeded` con 0 filas | La connection no tiene el stream seleccionado | En la pestaña *Schema*, actualizar el esquema y seleccionarlo |
| Al guardar cambios en el esquema, Airbyte ofrece limpiar los datos | Necesita recargar la tabla para aplicar el cambio | No aceptarlo sin un respaldo: con Append se pierde la historia de extracciones, y las APIs no la devuelven |
| `Failed to download extension "motherduck"` | Falla de red del conector de destino | Volver a correr el sync |
| La API responde 401 | No acepta el email y la contraseña de la interfaz | Usar el client ID y el client secret de la Application |
| La API responde 409 al disparar un sync | Ya hay otro en curso para esa connection | Esperar a que termine. La corrida de Prefect queda como fallida, y la siguiente vuelve a intentarlo en su horario |
