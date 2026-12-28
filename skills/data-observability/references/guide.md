# Observabilidad de pipelines y modelos · guía práctica

## Un job exitoso con una región sin datos

A las 12:00 UTC se esperaban tres regiones. El contrato sintético admite una hora de antigüedad. La última marca completa publicada de A es 11:58, la de B es 09:00 y C carece de evidencia. El máximo global oculta dos problemas.

Ejecutar `python3 scripts/freshness.py --demo`. [freshness.py](../scripts/freshness.py) acepta un objeto JSON con `at`, lista `expected`, mapa `watermarks` y `max_age_s` entero. Rechaza nombres de partición con espacios exteriores. Verifica los alias contra el calendario antes de normalizar. Devuelve estados en el orden esperado. Un instante exactamente en el límite es vigente. Una fecha futura requiere revisar el reloj. El programa supone marcas de publicación completas y no comprueba filas de origen.

| Señal | Diagnóstico inicial | Recuperación verificable |
|---|---|---|
| Marca ausente | Revisar calendario, actividad de la fuente y telemetría | Evidencia de la entrega esperada o exclusión autorizada |
| Marca atrasada | Localizar último paso completo y reintentos | Lector observa la versión completa dentro del plazo |
| Solo cambia la distribución | Comparar mezcla de segmentos, estacionalidad y tamaño | Revisar impacto cuando lleguen etiquetas |
| Monitor deja de informar | Revisar su propia ejecución | Recuperar latidos y reconciliar el intervalo perdido |

Ejemplo de deduplicación. Agrupar por producto, corte y dependencia fallida. Un segundo intento actualiza el incidente existente. Una partición nueva afectada amplía su alcance. Cerrar cuando se recupere el lector final y se cumpla la regla de recuperación acordada.

## Fuentes y aplicación

- [Google SRE Workbook](https://sre.google/workbook/alerting-on-slos/) explica el consumo del presupuesto de error.
- [Lakeflow Jobs system tables](https://docs.databricks.com/aws/en/admin/system-tables/jobs) ofrece fuentes para reconstruir ejecuciones e intentos.
- [Data profiling](https://docs.databricks.com/aws/en/data-governance/unity-catalog/data-quality-monitoring/data-profiling/monitor-output) distingue perfiles de datos y cambios de distribución.
