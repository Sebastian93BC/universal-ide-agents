---
name: dagster-dbt-verification
description: Comandos de verificación, backfill y criterios de revisión para proyectos cuyo módulo declara Dagster o dbt (module.yaml). Úsala al cambiar definiciones de Dagster o modelos de dbt, al preparar un backfill, o al revisar concurrencia de escritura sobre DuckDB.
---

# Verificación de Dagster y dbt

## Cuándo activarla
Solo si el `module.yaml` (o el `process.yaml` del proceso) declara `tool: dagster`. Si el módulo declara otra herramienta o `none`, no apliques esta skill.

## Verificación tras cambiar código
- Después de modificar definiciones de assets, schedules o sensores: `dg check defs`.
- Después de modificar modelos o macros de dbt: `dbt parse`, y luego la prueba unitaria del modelo (`unit_tests:` en el YAML de dbt) antes que la ejecución completa.
- Las variables de entorno se leen en tiempo de ejecución con `dg.EnvVar("VAR")`, no con `os.getenv("VAR")` al cargar el módulo.

## Concurrencia de escritura sobre DuckDB
- Un archivo `.duckdb` admite múltiples lectores solo si nadie escribe, o un único escritor sin lectores externos.
- Prefiere persistir las tablas intermedias como archivos Parquet inmutables, o usar DuckLake con datos en Parquet.
- Si varios assets escriben en un mismo `.duckdb`, limita la concurrencia del grupo: `op_tags={"dagster/concurrency_key": "duckdb_writer"}` con límite `1`.

## Backfill particionado
- Dagster: `dg launch --assets <activos> --partition <clave>` por cada partición, en orden cronológico.
- dbt: `dbt build --select <modelos> --vars '{"<variable>": "<valor>"}'` si las particiones se pasan como variables.
- Antes de lanzar, cuantifica las filas con una consulta de solo lectura; después valida el resultado.

## Incremental y microbatch (dbt 1.9+)
- `incremental_strategy='microbatch'` con `event_time`, `batch_size` y `lookback` para absorber eventos tardíos.
- Una tabla pública (Gold, marts) lleva `contract: {enforced: true}`.

## Revisión de pipelines Dagster/dbt
- Concurrencia: bloqueos de escritura sobre DuckDB o SQLite.
- Estrategia incremental: `microbatch` frente a `merge` según el volumen y los eventos tardíos.
- Idempotencia: un re-intento de la partición no duplica filas.
- Propagación de particiones: el `--vars` de dbt coincide con la partición de Dagster.

## Qué no hacer
- No hagas `dg launch` ni `dbt build` contra la base de un ambiente del cliente sin confirmación (ver `three-level-limits`).
- No borres una tabla existente para "limpiar" un backfill.
