---
name: mongodb-sharding-and-csfle-invariants
description: Invariantes de MongoDB en clústeres con sharding (covered queries con SHARDING_FILTER) y con cifrado de campos CSFLE (errores 31127, 9710000 y 17217 de crypt_shared).
trigger: model_decision
applyTo: "**/*.js,**/*.ts,**/*.py,**/*.json,**/*.md"
---

# Invariantes de MongoDB: sharding y CSFLE

1. **Covered Queries en Clusters Sharded (`PROJECTION_COVERED` + `SHARDING_FILTER`)**:
   - Coloca `$project` inmediatamente después de `$match` (incluyendo `_id: 0` y solo campos del índice) y asegura que todo índice secundario contenga la *shard key* para que `mongos` filtre chunks huérfanos sin `FETCH`.
2. **Restricciones CSFLE / `crypt_shared`**:
   - Nunca uses `$$ROOT` en colecciones con esquema CSFLE (Error `31127`), evita `$merge` desde clientes auto-encrypted hacia colecciones sin mapa criptográfico (Error `9710000`), y reemplaza `distinct()` sobre campos masivos por `$group` con cursor (Error `17217`).
