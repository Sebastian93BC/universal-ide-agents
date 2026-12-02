---
name: mongodb-bson-and-merge-invariants
description: Invariantes de MongoDB para datos transaccionales (semántica BSON con MISSING != null y Array > Number, escritura con $merge y aritmética en centavos).
trigger: model_decision
applyTo: "**/*.js,**/*.ts,**/*.py,**/*.json,**/*.md"
---

# Invariantes de MongoDB: BSON, `$merge` y centavos

1. **`MISSING != null` en el Lenguaje de Consulta vs. Agregación**:
   - En filtros `$match`, `{ campo: { $ne: "X" } }` devuelve documentos donde `campo` es `null` o no existe (`MISSING`), pero expresiones de agregación como `$ifNull` tratan ambos por igual. Valida explícitamente `{ campo: { $exists: true, $ne: null } }`.
2. **Orden de Tipos BSON (`Array > Number`)**:
   - En el orden canónico BSON, un `Array` es mayor que un `Number`. Nunca apliques `$gt`/`$lt` numérico sobre campos polimórficos sin filtrar o desempaquetar arrays primero.
3. **`$merge`: `whenMatched` es un pipeline. Nunca `whenMatched: "merge"` ni `"replace"`**:
   - `"merge"` es superficial: sustituye enteros los objetos anidados y copia todos los campos del documento nuevo, también los de creación. `"replace"` borra los campos que el documento nuevo no trae.
   - En los proyectos de `template-data-flow-automation`, qué campos nombra el pipeline y cuáles no lo dice `docs/standards/traceability-metadata.md` del proyecto: síguelo y no lo repitas.
   - Fuera de la plantilla: `whenMatched: [ { $set: { "campo": "$$new.campo" } } ]`, con solo los campos que escribe la operación.
4. **Aritmética Financiera en Centavos (`$toLong`)**:
   - Prohibido sumar montos monetarios en `double` IEEE 754. Convierte a centavos enteros con `$toLong: { $round: [{ $multiply: ["$monto", 100] }, 0] }` y divide entre `100` solo al presentar.

Sharding y CSFLE están en la regla `mongodb-sharding-and-csfle-invariants`.
