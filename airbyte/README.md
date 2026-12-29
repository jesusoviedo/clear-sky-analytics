# Extracción y carga con Airbyte

Acá empieza el dato: Airbyte lee Open-Meteo y NASA NeoWs y guarda las respuestas en MotherDuck, sin transformarlas. Se configura en su interfaz; esta carpeta tiene los dos conectores en YAML y la guía para dejarlo andando. Qué trae cada fuente y qué pasa después está en el [README principal](../README.md#cómo-viaja-el-dato).

## Instalar con abctl

Hace falta Docker en marcha y, según la [guía oficial](https://docs.airbyte.com/platform/using-airbyte/getting-started/oss-quickstart), 8 GB de memoria y 4 CPU.

El recurso principal para instalarlo en WSL, paso a paso, es este post: **[Instalar Airbyte en WSL](https://medium.com/@j92riquelme/instalar-airbyte-en-wsl-3f2f496188dc)**. Los comandos mínimos son:

```bash
# instala abctl (Linux y macOS)
curl -LsfS https://get.airbyte.com | bash -
# instala Airbyte; con menos de 4 CPU, agregar --low-resource-mode
abctl local install
# muestra el email y la contraseña para entrar
abctl local credentials
# verifica que esté corriendo
abctl local status
```

La interfaz queda en http://localhost:8000.

Airbyte corre dentro de un contenedor de Docker. Si está instalado pero la interfaz no responde, se lo vuelve a arrancar así y se espera unos minutos:

```bash
docker start airbyte-abctl-control-plane
```

## Fuentes

Son dos conectores propios, hechos en el **Connector Builder** y exportados como YAML. Cada archivo define el endpoint, los parámetros, el esquema y las transformaciones, sin valores de configuración:

| Conector | Archivo | Qué hace |
|---|---|---|
| API-Open-Meteo | [open_meteo.yaml](connectors/open_meteo.yaml) | Hace un pedido por ciudad y le agrega a cada respuesta el campo `city`, que la identifica |
| API-NASA | [nasa_neows.yaml](connectors/nasa_neows.yaml) | Pide los acercamientos de hoy (UTC) y los 7 días siguientes, y separa un registro por asteroide |

El conector de NASA también quita los campos `links` y `sentry_data`. Es importante conservarlo: la API repite la key dentro de esos campos y, si no se quitan, queda guardada en MotherDuck.

Para usarlos, con cada archivo:

1. En *Builder*, crear un conector con **Import a YAML** y elegir el archivo.
2. Cargar los valores de prueba y probar el stream, para confirmar que responde.
3. Publicarlo con **Publish**, con el nombre de la tabla.
4. En *Sources*, crear la fuente con el conector publicado y completar su configuración:

| Conector | Campo | Qué lleva |
|---|---|---|
| API-Open-Meteo | `hourly` | Variables del pronóstico, separadas por coma. El conector ya propone las que usa dbt |
| API-Open-Meteo | `cities` | Lista de ciudades, cada una con `city`, `latitude` y `longitude`. Los tests de dbt esperan `Asuncion` y `Encarnacion`, sin tilde |
| API-NASA | `api_key` | La API key de NASA, que se pide gratis en [api.nasa.gov](https://api.nasa.gov/). Se escribe solo en la interfaz de Airbyte |

Todos los campos son obligatorios.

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
| Falla el test `assert_raw_neo_sin_api_key` de dbt | La API key de NASA quedó dentro de los registros | Revisar que el conector siga quitando `links` y `sentry_data` (*Remove Fields*), y cambiar la key |
| El sync termina en `succeeded` con 0 filas | La connection no tiene el stream seleccionado | En la pestaña *Schema*, actualizar el esquema y seleccionarlo |
| Al guardar cambios en el esquema, Airbyte ofrece limpiar los datos | Necesita recargar la tabla para aplicar el cambio | No aceptarlo sin un respaldo: con Append se pierde la historia de extracciones, y las APIs no la devuelven |
| `Failed to download extension "motherduck"` | Falla de red del conector de destino | Volver a correr el sync |
| La API responde 401 | No acepta el email y la contraseña de la interfaz | Usar el client ID y el client secret de la Application |
| La API responde 409 al disparar un sync | Ya hay otro en curso para esa connection | Esperar a que termine. La corrida de Prefect queda como fallida, y la siguiente vuelve a intentarlo en su horario |
