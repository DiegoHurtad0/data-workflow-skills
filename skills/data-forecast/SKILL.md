---
name: data-forecast
description: "Design or review a forecasting evaluation, feature availability and leakage checks, baseline comparison, error by horizon and reproducible backtesting. Evaluar pronóstico de demanda, forecast por horizonte, MAE, sesgo y cortes temporales."
metadata:
  version: "1.2.0"
---

# Forecasting evaluation

Apply [data-rules](../data-rules/SKILL.md) first. Use data-feature-store to reconstruct historical inputs when a feature definition must change.
Design or review first. Run only under an explicit scoped execution task.

## Project context

Locate the dataset builder, feature definitions, training entry point, split logic, evaluation code and run metadata. Flag mixed training and evaluation paths or competing baselines with file evidence. Preserve the baseline reference, origins, feature availability and limitations for the next evaluation.
Use `data-layout` for missing structural context. Treat Copilot in Teams as a manual note source only.

## Procedure

1. Identify the decision, target, data grain, prediction time, horizon, frequency, timezone, eligible entities, lookback and how far ahead stakeholders act.
2. Map each variable to the earliest time it was available to the system. Reconstruct what was known at each origin. Exclude post-cutoff revisions, labels, future joins and features computed using future data. Record unresolved latency.
3. Choose an existing operational or agreed naive baseline and a time-ordered holdout. When appropriate use multiple rolling origins. Fit transformations on training data for each fold. Keep the final holdout separate from tuning.
4. Compare on identical populations and horizons. Confirm the metric and zero-denominator rule. Show relevant segment errors, signed bias, uncertainty or variability, sample sizes and missing coverage. Avoid inventing pass thresholds.
5. Return the evaluation protocol, baseline, evidence links, exact versions, risks and decision. Distinguish supported improvement, regression and inconclusive evidence. Do not infer deployment approval.

Example. For a seven-day prediction, a later booking correction cannot be used as a feature at an earlier origin unless its earlier availability is demonstrated. Return the availability gap before reporting performance.

## Reanudar una evaluación parcial

Conserva la población acordada aunque llegue una fila sin valor real, referencia o predicción. Marca esa cobertura como incompleta y solicita la pieza concreta. Una fila con valor cero sigue siendo válida. Revisa el instante de disponibilidad de las demás filas para que un dato ausente no oculte una corrección futura.

Si cambia el horizonte obligatorio, versiona el acuerdo y conserva la evaluación anterior como antecedente. Repite la comparación afectada con el nuevo conjunto de IDs y sus cortes antes de recomendar la promoción.

## Independent QA

Compare each required horizon across all eligible prediction IDs as well as within segments. Use the row-weighted `by_horizon` result from [the QA reference](../data-qa/references/offline.md) when the contract gives each prediction equal weight. For other weights derive the metric explicitly. An improving aggregate cannot override a failed required horizon. Check label maturity before interpreting either result.

For validation requests apply `data-qa` to the exact candidate, forecast origins and inputs. Verify preprocessing, label maturity and point-in-time availability separately. Compare the same forecast IDs and show errors per horizon and cohort. Keep methodological validity separate from any performance target.

## Continuity

Return one `data-memory` delta with verified paths and revision, changes since the previous observation, unresolved items and the smallest next test. If read-only, hand it to the designated record writer as unsaved. Do not copy internal information into the skills source.

## Universo congelado

Fija los pares ID de predicción y horizonte antes de ver las salidas. Cada ID pertenece a un horizonte. Usa filas de ID, horizonte, real, referencia, candidato, disponibilidad y origen. Los dos últimos son enteros del mismo reloj. Este ejemplo permite igualdad al corte. Una intersección de IDs puede esconder abandonos. Compara MAE por horizonte con el cálculo de QA. Sigue pendiente revisar madurez, incertidumbre y selección del modelo.

Ejemplo local de [assess](scripts/decision.py) con datos sintéticos. El resultado esperado es `coverage_gap`.

```json
{"population":[["a",7],["b",7]],"rows":[["a",7,4,2,4,3,4]]}
```
