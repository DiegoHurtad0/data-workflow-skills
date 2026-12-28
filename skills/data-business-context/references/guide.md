# Contexto de negocio y métricas · guía práctica

## Ocupación de dos propiedades

Ejemplo sintético de una misma fecha de estancia en USD. Las noches disponibles son 10 y 100, las vendidas 5 y 90, y el ingreso de habitación 500 y 7,200. Este ejemplo supone un registro por propiedad y día, sin ajustes, sobreventa ni conversiones monetarias.

| Indicador | Cálculo agregado | Resultado |
|---|---|---|
| Ocupación | 95 / 110 | 86.36 % |
| ADR | 7,700 / 95 | 81.05 USD |
| RevPAR | 7,700 / 110 | 70.00 USD |

El promedio simple de 50 % y 90 % da 70 %. Ese indicador pondera propiedades por igual. Conservar precisión antes de redondear para validar RevPAR como ADR por la fracción de ocupación cuando ambos usan la misma población y ADR está definido.

Ejecutar `python3 scripts/rooms.py --demo`. [rooms.py](../scripts/rooms.py) acepta por entrada estándar una lista JSON con `property`, `stay` en formato ISO, `currency`, `sold`, `available` y `cents`. Los tres últimos campos son enteros y el ingreso se expresa en centavos. Exige identificadores de propiedad sin espacios en los extremos. Si hay ambigüedad, reconciliar la clave con el catálogo antes de sumar. Rechaza combinaciones fuera del ejemplo. Un denominador cero devuelve null. Una lista vacía deja la población sin evidencia.

## Reserva cancelada después del corte

Una estancia reservada el lunes para el viernes y cancelada el jueves puede contar en una proyección hecha el martes. Verificar si la variable pedida es inventario reservado al martes o producción realizada del viernes. Pedir la versión histórica pertinente sin inferir que la cancelación ya se conocía. Vincular el resultado al contrato de data-feature-store.

## Fuentes y aplicación

- [Unity Catalog metric views](https://docs.databricks.com/aws/en/metric-views/) permite centralizar definiciones y cambiar el nivel de agregación.
- [Semantic models de dbt](https://docs.getdbt.com/docs/build/semantic-models) separa entidades, dimensiones, medidas y tiempo.
- [Glosario STR de CoStar](https://www.costar.com/products/str-benchmark/resources/glossary) ofrece definiciones hoteleras públicas para contrastar con las internas.
