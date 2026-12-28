---
name: data-impact
description: "Map the impact of a data or feature change before execution. Decide between isolated checks, integrated QA and further investigation using repository evidence. Impacto de una lógica compartida, cambios de fecha y dependencias entre consumidores y salidas regionales. Decidir qué lectores volver a probar cuando una línea de calendario alimenta varios informes."
metadata:
  version: "1.2.0"
---

# Establish the minimum sufficient validation

Apply [data-rules](../data-rules/SKILL.md) first. For feature changes trace existing readers and send affected cutoffs and keys to data-feature-store.
Read only. No jobs or data queries are required for this step.

## Project context

Read the existing project map and verify it against actual project paths, including job definitions, shared libraries and isolated QA notebooks. Flag any stale map entry and name the dependent validation that could be missed.
Use `data-layout` for missing structural context. Treat Copilot in Teams as a manual note source only.

## Procedure

1. Read the scoped ticket and applicable repository instructions. Confirm which code version you can see. Locate the real entry point, dependency chain, output and existing tests. Cite paths and symbols. Record any unseen dynamic dispatch or configuration.
2. Map changed function → intermediates → final joins → consumers. Identify each affected domain and whether the change affects grain, eligibility, dates, deduplication, keys or the consolidated population.
3. Check whether a skip-if-exists condition can reuse stale results. Inspect both the output path and the path used by the existence check. Note which input snapshot and code version need verification.
4. Choose a route per criterion.
   - Isolated. A local change has bounded consumers and the criterion only covers that output. Validate the affected slice and state which joins remain untested.
   - Integrated. A shared transformation affects downstream results, or the criterion concerns final population or joins. Test affected end products against the same cutoff and independently derived expectations.
   - Unknown. Give the smallest missing lookup that would settle the decision. Do not run a blanket rebuild as a substitute for scope analysis.
5. Return a compact table with domain, dependency evidence, risk, recommended test, target to verify and missing evidence. Suggest a run order only when justified by dependencies, cost or early QA value.

Example. An isolated call-count table may legitimately omit customers without events. Changing a shared date calculation can affect all downstream domains even if one notebook diff is small.

## Continuity

Return one `data-memory` delta with verified paths and revision, changes since the previous observation, unresolved items and the smallest next test. If read-only, hand it to the designated record writer as unsaved. Do not copy internal information into the skills source.

## Correcciones entre jornadas

Ante un cambio tardío, identifica el productor y la versión sustituida. Recorre los consumidores directos y transitivos. Separa la lista de lectores afectados de los resultados ya construidos que necesitan revalidación. Conserva los lectores pendientes como dependencias. No reinicies automáticamente ramas independientes.

Comprueba que cada lector sea único y tenga un identificador inequívoco. Si aparecen duplicados, espacios exteriores o delimitadores que hagan ambigua la salida, informa alcance desconocido y contrasta los identificadores con el catálogo. Nunca fusiones claves por parecido.

## Dependencias incompletas

Recorre todas las ramas alcanzables desde el origen. Una lista vacía identifica una hoja explícita. Una rama ausente, dinámica o cíclica impide acotar la prueba. Conserva los lectores confirmados y anota el vínculo pendiente. Antes de aislar exige que el criterio sea local y comprueba por separado las reutilizaciones de resultados.

Ejemplo local de [assess](scripts/decision.py) con datos sintéticos. El resultado esperado es `unknown:b,c`.

```json
{"start":"a","graph":{"a":["b","c"],"b":[]},"readers":["b","c"]}
```
