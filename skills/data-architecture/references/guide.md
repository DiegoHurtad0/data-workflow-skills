# Arquitectura de datos · guía práctica

## Tres notebooks repiten el cálculo de noches

Dos notebooks miden noches de estancia y el tercero mide noches reservadas al corte de venta. Buscar pruebas y contratos antes de compartir el cálculo. La similitud textual puede ocultar dos definiciones de negocio.

| Alternativa | Riesgo | Prueba de decisión |
|---|---|---|
| Conservar los tres | Divergencia futura | El coste de mantener copias es bajo y existen pruebas de contrato |
| Extraer una función pura para los dos compatibles | Cambios en importaciones y zona horaria | Ejecutar las pruebas de ambos lectores y comprobar la ruta del job |
| Sustituir por una tabla central | Aumenta la dependencia del refresco | Exige un dueño, SLA y recuperación compatibles |

Una propuesta mínima mantiene las rutas de los notebooks, conserva la lectura y escritura en sus puntos originales, y traslada solo la normalización común a un módulo testeado. El tercer lector conserva su semántica. Si los resultados divergen se restaura el import anterior y se mantiene aislada la salida candidata.

## Registro de decisión reutilizable

Guardar en la ubicación aprobada el identificador, la pregunta, los consumidores afectados, los requisitos, las alternativas descartadas con motivo, la evidencia y el responsable de aceptación. Anotar el criterio para reconsiderar la tabla compartida, por ejemplo un nuevo consumidor con una necesidad de latencia ya confirmada.

## Fuentes y aplicación

- [Databricks Medallion](https://docs.databricks.com/aws/en/lakehouse/medallion) describe responsabilidades por nivel de calidad.
- [Declarative Automation Bundles](https://docs.databricks.com/aws/en/dev-tools/bundles/) ayuda a detectar dependencias de despliegue fuera de los notebooks.
- [AWS ADR](https://docs.aws.amazon.com/prescriptive-guidance/latest/architectural-decision-records/adr-process.html) sustenta el historial de decisiones y sustituciones.
