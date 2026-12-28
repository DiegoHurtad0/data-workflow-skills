# Diseño y evaluación de experimentos · guía práctica

## Una mejora aparente con asignación anómala

Un experimento sintético asigna usuarios independientes al 50/50 y observa 600 frente a 400. Antes de interpretar ventas, comprobar la versión del asignador, cambios de tráfico, asignaciones repetidas y pérdidas de registro por rama. Reconstruir conteos antes y después de aplicar filtros.

Ejecutar `python3 scripts/allocation.py --demo`. [allocation.py](../scripts/allocation.py) recibe un objeto JSON con conteos únicos `a` y `b`, proporción planificada `share_a` y umbral predefinido `alpha`. El ejemplo usa 0.01 solo para ilustrar. Devuelve el estadístico de Pearson de un grado de libertad y p aproximada. Para el ejemplo son 40 y aproximadamente 2.54 × 10⁻¹⁰. Investigar la discrepancia. El resultado no identifica su causa.

El cálculo supone dos ramas independientes con probabilidades fijas y sin parámetros estimados. Se abstiene con grupos pequeños. Si hay clústeres, cuotas, cambios de reparto o reglas adaptativas, modelar el mecanismo real. Un conteo 600/400 bajo asignación planificada 60/40 no produce esa misma señal.

## Tarjeta anterior al lanzamiento

- Población elegible, hipótesis, responsable y mecanismo de exposición.
- Unidad aleatoria, posible contaminación, bloqueo, ventana y pérdida esperada.
- Objetivo, métrica primaria, límites de daño y fuentes de varianza.
- Efecto mínimo en unidades originales, tamaño, potencia y calendario.
- Regla de parada, multiplicidad, tratamiento de faltantes y decisión si emerge un fallo de instrumentación.

Ejemplo de interpretación. Una conversión de 10 % a 11 % representa +1 punto porcentual y +10 % relativo. Sin intervalo válido, maduración y controles de daño, la diferencia descriptiva no resuelve la decisión.

## Fuentes y aplicación

- [Microsoft Research SRM](https://www.microsoft.com/en-us/research/group/experimentation-platform-exp/articles/diagnosing-sample-ratio-mismatch-in-a-b-testing/) explica el diagnóstico de desbalances de asignación.
- [Diseño previo](https://www.microsoft.com/en-us/research/group/experimentation-platform-exp/articles/patterns-of-trustworthy-experimentation-pre-experiment-stage/) orienta la hipótesis y el tamaño de muestra.
- [Seguimiento experimental](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-during-experiment-stage/) explica el riesgo de decisiones intermedias repetidas.
- [SciPy Pearson](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.chisquare.html) delimita supuestos y límites del contraste.
- [Statsmodels power](https://www.statsmodels.org/stable/generated/statsmodels.stats.power.NormalIndPower.solve_power.html) permite explorar tamaño, potencia y asignación bajo supuestos de dos muestras independientes.
