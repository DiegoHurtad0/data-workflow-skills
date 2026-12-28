# Desarrollo en Databricks · guía práctica

## Dos versiones en un microbatch

El destino contiene A con revisión 2 y valor 10. El lote contiene A con revisión 3 y valor 12 dos veces, y B con revisión 1 y valor 0. La regla sintética da prioridad a la mayor revisión por clave.

| Caso | Estado esperado |
|---|---|
| Primera ejecución | A vale 12 y B vale 0, una fila por clave |
| Reintento idéntico | Mismo estado lógico y sin notificación duplicada |
| Llega A con revisión 1 | A conserva la revisión 3 |
| Llegan A3 con valores 12 y 15 | Detener por conflicto, conservar la última versión válida |
| Falla la segunda salida después del primer commit | Verificar recibos por destino y reconciliar solo lo pendiente |

### Secuencia de revisión

1. Distinguir duplicados idénticos de conflictos con igual clave y revisión. Contar nulos y claves repetidas antes de escribir. Si hay empates incompatibles, ordenar arbitrariamente por un ID escondería el problema.
2. Comparar la revisión entrante con la persistida. Reducir filas del origen por sí solo permite que un lote atrasado sobrescriba una revisión nueva.
3. Confirmar que la condición de coincidencia identifica la entidad correcta. Una condición que excluye versiones antiguas del propio emparejamiento puede enviarlas por el camino de inserción.
4. Probar actualización, inserción, repetición y baja en un destino aislado. Confirmar explícitamente qué debe pasar si una actualización cambia la partición.

Un resultado local no verifica el runtime de Databricks. Registrar las diferencias de versión y la evidencia que falta para autorizar una ejecución.

## Fuentes y aplicación

- [Databricks Bundles](https://docs.databricks.com/aws/en/dev-tools/bundles/) relaciona código y recursos desplegables.
- [Delta MERGE](https://docs.databricks.com/aws/en/delta/merge) sustenta la deduplicación previa de la fuente.
- [foreachBatch](https://docs.databricks.com/aws/en/structured-streaming/foreach) explica las garantías del reintento.
- [Reparación de jobs](https://docs.databricks.com/aws/en/jobs/repair-job-failures) ayuda a delimitar tareas afectadas.
- [Databricks Core](https://github.com/databricks/databricks-agent-skills/blob/main/skills/databricks-core/SKILL.md) inspira verificar el destino antes de elegir operaciones.
