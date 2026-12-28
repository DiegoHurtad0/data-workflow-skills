# Investigación de fallos · guía práctica

## El job termina bien pero cambió la suma

Se esperan dos reservas por un total de 150. Después de unir una dimensión histórica hay tres filas y el total es 250. El número de claves distintas sigue en dos.

| Hipótesis | Prueba que discrimina | Resultado sintético |
|---|---|---|
| Duplicado de origen | Contar por clave antes del join | Una fila por clave |
| Dos intervalos de vigencia coinciden | Contar coincidencias por clave y fecha | Dos para la reserva de 100 |
| Reintento de escritura | Comparar salida anterior a la publicación con lo persistido | Ambas ya suman 250 |

El primer cambio ocurre en el join. Comprobar si los intervalos se solapan o si la condición usa dos extremos inclusivos. Probar un instante a cada lado y exactamente en la frontera. Corregir según el contrato temporal. Un DISTINCT podría eliminar operaciones legítimas. Si el origen histórico quedó sobrescrito, comunicar qué parte de la hipótesis queda sin verificar.

## Señales adicionales

- Una tarea de Spark falla repetidamente en la misma partición. Revisar volumen, formato y distribución por partición antes de aumentar cómputo.
- Solo falla el notebook interactivo. Comparar orden de celdas, variables heredadas, parámetros, archivos y dependencias con un arranque limpio.
- Falla la lectura tras cambiar permisos. Comparar la identidad efectiva contra el recurso requerido con data-security. Evitar probar con una identidad más privilegiada.

## Fuentes y aplicación

- [Google SRE](https://sre.google/sre-book/effective-troubleshooting/) orienta el uso de hipótesis refutables.
- [Spark UI](https://docs.databricks.com/aws/en/optimizations/spark-ui-guide/) permite localizar etapas y tareas anómalas.
- [Git bisect](https://git-scm.com/docs/git-bisect) acota regresiones reproducibles por revisión.
- [Systematic debugging](https://github.com/obra/superpowers-skills/blob/main/skills/debugging/systematic-debugging/SKILL.md) inspira separar investigación y corrección.
