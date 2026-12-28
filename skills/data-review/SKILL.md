---
name: data-review
description: "Perform an independent, read-only review of a Jira-scoped data science diff and its evidence. Find material correctness defects and gaps before QA or PR. Revisar en lectura un diff, verificar la evidencia de un cambio, localizar defectos y validar la referencia al snapshot."
metadata:
  version: "1.1.0"
---

# Independent review

Apply [data-rules](../data-rules/SKILL.md) first. Review the actual destination ref, final trailers, generated footers and policy conflicts. Report any gap without editing.
Do not edit, stage, run jobs or post findings remotely.

## Project context

Verify the actual tree at the requested revision. Compare intended file responsibilities with observed imports, notebook paths, test placement and deployment configuration. For each proposed move check the rollback path and whether the original failure mode was actually addressed.
Use `data-layout` for missing structural context. Treat Copilot in Teams as a manual note source only.

## Procedure

1. Compare the contract revision and exact base and head to the reviewed snapshot. Check for additional local edits. If the head differs, label the review partial or blocked for that revision. Do not credit another commit.
2. Read the actual diff, callers, tests and evidence. Derive an expected outcome from the agreement before accepting the implementation's rationale.
3. Try to falsify the change using a small concrete case. Check join fan-out, grain, nulls, ties, boundary dates, timezone, late events, time leakage, cache freshness and consumer compatibility as relevant.
4. Inspect final changes for hardcoded QA references, debug cells, notebook outputs, accidental secrets and unrelated files. Never repeat sensitive content. Identify the minimum test that would expose a suspected defect.
5. Return findings ordered by impact. Include path and line or symbol, triggering input, expected and observed behavior, effect and suggested verification. Separate confirmed defects from missing evidence and stylistic preferences. If none are substantiated, say so and list untested scope.

Example. A valid isolated aggregate can still multiply rows in a final join. Require a join-specific check only when the agreed change affects that consumer. Code review is separate from stakeholder acceptance.

## Continuity

Return one `data-memory` delta with verified paths and revision, changes since the previous observation, unresolved items and the smallest next test. If read-only, hand it to the designated record writer as unsaved. Do not copy internal information into the skills source.

## Prueba de frontera

Comprueba el par base y candidato inspeccionado. En una unión que exige una única coincidencia, prueba el instante de transición entre intervalos. Para el ejemplo el inicio es inclusivo y `inclusive` controla el extremo superior. Distingue duplicación de huecos. Una coincidencia en ese punto no cubre el resto del diff.

Ejemplo local de [assess](scripts/decision.py) con datos sintéticos. El resultado esperado es `fanout`.

```json
{"requested":["a","b"],"inspected":["a","b"],"windows":[[1,3],[3,6]],"day":3,"inclusive":true}
```
