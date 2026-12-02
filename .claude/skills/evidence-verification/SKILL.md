---
name: evidence-verification
description: Protocolo de evidencia para revisiones de código, consultas, pipelines o diffs, con etiquetado ([VERIFICADO] o [INFERIDO]) y clasificación (DEFECTO, CONDICIONAL, ENDURECIMIENTO, PROPUESTA). Úsala solo cuando la persona pida revisar o auditar. No es para planes ni para el trabajo normal.
---

# Protocolo de evidencia para revisiones

Se aplica a una revisión: un diff, una operación, un pipeline o un esquema que la persona pidió revisar. Fuera de una revisión, los planes y las respuestas siguen la forma que dé el proyecto, sin etiquetas ni clasificación.

1. **Verificación previa obligatoria**: nunca afirmes que un campo, índice, tabla, variable de entorno o archivo "no existe" o "está roto" sin haber inspeccionado antes las definiciones reales en el repositorio (`schema.yml`, `$jsonSchema`, migraciones, recursos de la herramienta, nodos upstream).
2. **Etiquetado de evidencia**:
   - `[VERIFICADO]`: confirmado directamente en archivo y línea del repositorio.
   - `[INFERIDO]`: deducción que depende de un estado externo (por ejemplo, la base de datos en vivo); indica qué comando o consulta confirma la hipótesis.
3. **Taxonomía de hallazgos**:
   - `DEFECTO`: error garantizado o pérdida de datos bajo el contrato actual.
   - `CONDICIONAL`: fallo si ocurre una condición de borde plausible.
   - `ENDURECIMIENTO`: guardarraíl operativo recomendado (timeout, `--dry-run`, índice cubierto, control de regresión).
   - `PROPUESTA`: mejora opcional de estilo o mantenibilidad.
