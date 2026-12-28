# Aprendizaje de incidentes y correcciones · guía práctica

## De una corrección a una prueba permanente

Un job repitió la misma partición tras un timeout. El destino ya había confirmado la primera escritura. Dos reintentos del mismo lote corresponden al mismo incidente. El patrón que interesa es la combinación de escritura confirmada, reintento y falta de idempotencia.

1. Reproducir el mismo microbatch dos veces sobre un destino aislado. Medir filas por clave antes y después.
2. Repetir con una corrección legítima posterior. Una solución que ignora todos los cambios posteriores falla este control.
3. Proponer la prueba de regresión para ese productor. Conservar el hallazgo como provisional hasta tener evidencia. Una regla global requeriría una decisión explícita.
4. Medir lotes duplicados por lotes reintentados comparables. Sin reintentos observados, la eficacia sigue abierta.

## Cómo reutilizar data-memory

En el [historial ya disponible](../../data-memory/assets/journal.md), usar `id` para el evento único, `project` para el ámbito, `observed_at` con zona y `source` para la revisión autorizada. En `change` resumir la referencia de la lección, condición, mecanismo y límite. En `next` guardar prueba, responsable y condición de revisión. Usar `status` según la evidencia. Un resultado posterior se agrega con otro ID y referencia al anterior. Conservar el expediente detallado en su sistema de origen.

Si una sesión futura descubre que la partición fue duplicada por un join, abrir otro diagnóstico. La semejanza del síntoma no prueba que el mismo arreglo sea válido.

## Fuentes y aplicación

- [Google SRE Postmortem Culture](https://sre.google/sre-book/postmortem-culture/) orienta la revisión sin culpas y los criterios de captura.
- [Google SRE Workbook](https://sre.google/workbook/postmortem-culture/) vincula acciones preventivas con responsables y seguimiento.
