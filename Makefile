.DEFAULT_GOAL := ayuda
SERVICIOS := uv run python orchestration/servicios.py
DBT := cd clear_sky_py && uv run --env-file ../.env dbt

.PHONY: ayuda uv verificar levantar levantar-metabase levantar-prefect pipeline bajar \
	sync sync-open-meteo sync-neows dbt-run dbt-build dbt-freshness test flujo-open-meteo flujo-neows

## Lista los comandos
ayuda:
	@awk '/^## / { texto = substr($$0, 4); next } \
		/^[a-z-]+:/ && texto { split($$0, regla, ":"); printf "  make %-20s %s\n", regla[1], texto } \
		{ texto = "" }' $(MAKEFILE_LIST)

uv:
	@command -v uv >/dev/null || { echo "Falta uv: https://docs.astral.sh/uv/"; exit 1; }

## Chequea requisitos, .env, servicios y MotherDuck, sin cambiar nada
verificar: uv
	@$(SERVICIOS) verificar

## Levanta Metabase y Prefect, y verifica todo
levantar: uv
	@$(SERVICIOS) levantar

## Levanta solo Metabase
levantar-metabase: uv
	@$(SERVICIOS) levantar-metabase

## Levanta solo el servidor de Prefect, en segundo plano
levantar-prefect: uv
	@$(SERVICIOS) levantar-prefect

## Atiende los horarios del pipeline (Ctrl+C para detenerlo)
pipeline: uv
	uv run python orchestration/pipeline.py

## Detiene Metabase y Prefect, sin borrar datos (antes, detener make pipeline)
bajar: uv
	@$(SERVICIOS) bajar

## Sincroniza las dos fuentes con Airbyte, sin dbt
sync: uv
	@$(SERVICIOS) sync

## Sincroniza solo Open-Meteo, sin dbt
sync-open-meteo: uv
	@$(SERVICIOS) sync-open-meteo

## Sincroniza solo NASA NeoWs, sin dbt
sync-neows: uv
	@$(SERVICIOS) sync-neows

## Construye los modelos de dbt, sin tests
dbt-run: uv
	$(DBT) run

## Construye los modelos de dbt y corre los tests
dbt-build: uv
	$(DBT) build

## Muestra cuándo se cargó por última vez cada fuente
dbt-freshness: uv
	$(DBT) source freshness

## Corre los tests de Python, sin tocar los servicios
test: uv
	uv run pytest

## Corre el flujo de Open-Meteo: sync y dbt build (necesita make pipeline)
flujo-open-meteo: uv
	@$(SERVICIOS) flujo-open-meteo

## Corre el flujo de NASA NeoWs: sync y dbt build (necesita make pipeline)
flujo-neows: uv
	@$(SERVICIOS) flujo-neows
