# Rendimiento y costo · guía práctica

## El tiempo baja pero el consumo sube

Tres pares ilustrativos usan la misma instantánea y producen resultados idénticos. Los pares duran 100/80, 90/81 y 110/77 segundos. La mediana de las reducciones relativas por par es 20 %. El consumo comparable pasa de 10 a 12 unidades en cada par. La reducción de tiempo no permite afirmar ahorro.

Usar [paired.py](../scripts/paired.py) con `python3 scripts/paired.py --demo` desde la carpeta de la skill. Recibe por entrada estándar una lista JSON de pares con `id`, `baseline_s`, `candidate_s`, `baseline_units`, `candidate_units`, `matched` y `equivalent`. Los identificadores de corrida deben ser únicos y carecer de espacios en los extremos. Los dos indicadores son evidencia previa del operador. El programa rechaza pares sin esa confirmación. Las unidades deben ser homogéneas. La salida es descriptiva.

| Evidencia | Siguiente comprobación | Error frecuente |
|---|---|---|
| Perfil ausente | Revisar si se usó caché de resultados | Comparar con ejecución completa |
| Una tarea domina la etapa | Ver distribución de claves y bytes, además de reintentos | Aumentar el tamaño del clúster por defecto |
| El join multiplica filas | Verificar grano y vigencia | Optimizar una respuesta incorrecta |
| Mucha espera antes de ejecutar | Separar cola y arranque del trabajo SQL | Reescribir el query sin medir el cuello de botella |

Una lectura de DBU necesita ventana, SKU y asignación de recursos. Si el recurso es compartido, informar el alcance de atribución disponible y dejar el costo por consulta sin estimar cuando falten datos.

## Fuentes y aplicación

- [Query Profile](https://docs.databricks.com/aws/en/sql/user/queries/query-profile) permite separar operadores y efectos de caché.
- [Spark SQL tuning](https://spark.apache.org/docs/latest/sql-performance-tuning.html) orienta el diagnóstico de particiones, joins y memoria.
- [Billable usage](https://docs.databricks.com/aws/en/admin/system-tables/billing) define campos de unidad y cantidad.
