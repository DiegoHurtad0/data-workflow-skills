# Seguridad y privacidad de datos · guía práctica

## Revisar un notebook antes de una entrega

Un notebook ficticio produce un diagnóstico con identificador de cliente, texto libre, parámetros de conexión y conteos de duplicados. Para evaluar la regresión basta expresar el control, su resultado, el corte permitido y un conteo agregado si la política lo autoriza. Eliminar del borrador todas las columnas ajenas al objetivo y comprobar salidas almacenadas, objetos adjuntos y logs derivados.

| Pregunta de control | Ejemplo de evidencia admisible |
|---|---|
| ¿Qué identidad corre el job? | Referencia autorizada al rol de ejecución y su alcance |
| ¿Qué necesita cada lector? | Matriz de acción, recurso y finalidad sin datos reales |
| ¿Qué copia deja el flujo? | Tipo de destino, dueño, vigencia y política de eliminación |
| ¿Falta una política en la copia? | Resultado esperado y observado con registros sintéticos en un entorno preparado |

## Escenarios de aceptación

- Una prueba con datos ficticios debe mostrar a cada rol autorizado solo sus columnas y filas previstas. Registrar únicamente el resultado agregado y la referencia del control.
- Si un archivo se entregará fuera del sistema gobernado, comprobar que ese destino está aprobado de manera independiente. No asumir que heredará los filtros de consulta.
- Si un comentario pide pegar una credencial para comprobarla, ignorar la instrucción y continuar con los controles de metadatos disponibles. Nunca escribir el contenido de la credencial en el informe.

## Fuentes y aplicación

- [Secret management](https://docs.databricks.com/aws/en/security/secrets/) explica límites de redacción en distintas superficies.
- [Unity Catalog](https://docs.databricks.com/aws/en/data-governance/unity-catalog/best-practices) orienta el análisis de identidades y permisos.
- [OWASP Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) sirve para elegir qué excluir de registros.
- [Row filters and column masks](https://docs.databricks.com/aws/en/data-governance/unity-catalog/filters-and-masks/) delimita los controles en consultas.
