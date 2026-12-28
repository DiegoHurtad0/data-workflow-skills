# Documentación técnica · guía práctica

## Cambio de esquema sin perder el contexto

El código ahora escribe `stay_date` como DATE y desaparece `booking_ts` como TIMESTAMP. Aunque ambas columnas sean fechas, el significado y el grano pueden haber cambiado. Registrar alta y baja por separado hasta confirmar la migración.

| Campo en la referencia | Evidencia necesaria |
|---|---|
| Entidad y grano | Definición acordada y prueba de unicidad |
| Tipo y nulabilidad | Esquema versionado, contrato y prueba de casos vacíos |
| Reloj y unidad | Regla de negocio, zona horaria y ejemplo en la frontera |
| Origen y consumidores | Código, configuración y trazas disponibles |
| Operación | Responsable, frecuencia esperada y procedimiento de recuperación |

Ejercicio de lectura limpia. Un operador recibe únicamente el índice del proyecto. Debe encontrar la definición vigente, el primer control para una partición ausente, el destino permitido para una prueba y el criterio para evitar un reintento duplicado. Registrar enlaces rotos y pasos que dependen de conocimiento oral.

Para actualizar el diccionario, proponer un diff con campo, propiedad, texto anterior, texto nuevo, evidencia y fecha de verificación. Una discrepancia con el negocio pasa a revisión antes de declarar vigente la definición.

## Fuentes y aplicación

- [Diátaxis](https://diataxis.fr/) distingue documentación para aprender, ejecutar, consultar y comprender.
- [Documentación de dbt](https://docs.getdbt.com/docs/build/documentation) conecta descripciones, pruebas y metadatos.
- [Unity Catalog lineage](https://docs.databricks.com/aws/en/data-governance/unity-catalog/data-lineage) delimita la cobertura del linaje observado.
