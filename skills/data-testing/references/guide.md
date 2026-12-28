# Pruebas de datos · guía práctica

## Una prueba que detecta duplicados invisibles

Esperado A, A, B. Obtenido A, B, B. El conjunto de valores y el número de filas coinciden. La comparación por multiplicidad debe fallar.

Ejemplo para un conjunto sintético de filas pequeñas en PySpark. Alinear columnas explícitamente antes de operaciones que comparan por posición. Este ejemplo exige igualdad de esquema, incluidos los metadatos.

```python
assert actual.schema == expected.schema
assert actual.exceptAll(expected).limit(1).count() == 0
assert expected.exceptAll(actual).limit(1).count() == 0
```

Para números aproximados, establecer primero la tolerancia y una clave de emparejamiento válida. Comparar la ausencia de la clave por separado. Redondear ambos resultados puede ocultar errores de frontera.

### Matriz de mutaciones

| Cambio probado | Resultado esperado | Regresión detectable |
|---|---|---|
| Cambiar el orden de entrada | Mismas filas con multiplicidad | Dependencia accidental del orden |
| Agregar un evento después del corte | Pasado idéntico | Fuga temporal |
| Repetir el lote | Mismo estado lógico | Append duplicado |
| Reemplazar cero por nulo | Aserción falla si son distintos | Imputación silenciosa |

Para una comprobación local independiente ejecutar `python3 scripts/bag.py --demo`. [bag.py](../scripts/bag.py) compara filas JSON planas con tipos exactos y sin orden. Recibe por entrada estándar un objeto JSON con dos listas de filas, `expected` y `actual`. Devuelve `same_rows` y conteos de registros ausentes y sobrantes. No verifica metadatos Spark.

## Fuentes y aplicación

- [Pruebas de PySpark](https://spark.apache.org/docs/latest/api/python/getting_started/testing_pyspark.html) describe utilidades y sesiones de prueba.
- [Pruebas unitarias de dbt](https://docs.getdbt.com/docs/build/unit-tests) delimita pruebas de lógica mediante entradas simuladas.
- [Parametrización en pytest](https://docs.pytest.org/en/stable/how-to/parametrize.html) permite probar distintas fronteras sobre el mismo contrato.
- [Skill de dbt Labs](https://github.com/dbt-labs/dbt-agent-skills/blob/main/skills/dbt/skills/adding-dbt-unit-test/SKILL.md) aporta patrones de fixtures según el modelo.
- [PySpark exceptAll](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.exceptAll.html) especifica cómo se conservan duplicados y se resuelven posiciones.
