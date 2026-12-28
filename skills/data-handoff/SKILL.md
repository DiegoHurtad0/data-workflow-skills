---
name: data-handoff
description: "Resume or conclude a data ticket session by reconciling evidence with the current revision and drafting a short handoff or Jira update without posting. Preparar relevo, comentario de Jira y resumen de pendientes para el siguiente turno."
metadata:
  version: "1.3.0"
---

# Prepare the next handoff

Apply [data-rules](../data-rules/SKILL.md) first. Include the effective rules revision when relevant. Preserve human ownership and omit optional tool credit lines. Verify the destination before claiming a rule is shared.
Return a draft unless explicitly designated to maintain the private ticket record.

## Project context

Locate the actual project index, ticket folder, prior handoff and referenced code before drafting. Resolve renamed paths against the current revision. Link durable project decisions once. Reuse the authorized ticket store and preserve its revision checks.
Use `data-layout` for missing structural context. Treat Copilot in Teams as a manual note source only.

## Procedure

1. Check the stable ticket identity, latest agreed scope and record revision. Keep the official Jira observation and timestamp separate from technical work, evidence type, result and acceptance.
2. Compare incoming results to the relevant criterion, exact artifact revision and data cutoff. Attribute secondhand reports. Flag missing, contradictory or superseded evidence. Preserve older entries. Deduplicate by event or run ID and code revision.
3. If authorized as the sole record editor, reread before writing. Reconcile conflicts first. Append the verified delta and update the current handoff once, then verify it by rereading. If the write result is uncertain, inspect before retrying. Otherwise return only a suggested delta to the designated editor.
4. Return a brief transfer with key, contract and record revisions, author and next owner, mode, branch and commit if relevant, permitted scope, evidence links, gaps and one action. Acknowledge receipt only after checking the referenced version.
5. If requested, draft a Jira comment in plain English with the change, evidence, limitations and next step. Do not post, transition, deploy or assign. Avoid commitments to timing or other people's actions.

Example. A notebook output exists but its snapshot is unknown. Record output generation as reported, freshness as unverified and the next step as checking the run parameters. Do not call the ticket complete.

## Verify the next session

Bind each decision to the stable issue, contract version, record revision, candidate, input snapshot and domain. Preserve the QA result, open checks and a next owner separately. A control that catches a defect does not make the product acceptable. If any binding changes, keep the prior result as history and identify the smallest affected recheck. A new session must reread the canonical state before writing. Conflicting edits require a fresh read, never a blind retry.

## Continuity

Return one `data-memory` delta with verified paths and revision, changes since the previous observation, unresolved items and the smallest next test. If read-only, hand it to the designated record writer as unsaved. Do not copy internal information into the skills source.

## Recuperar una sesión interrumpida

Lee la revisión canónica antes de reintentar. Comprueba la identidad estable, contrato, revisión, artefacto, corte y dominio contra el registro de trabajo. Si falta únicamente la última anotación en el diario y la historia previa coincide, el responsable autorizado puede reconstruirla con el ID original y verificar la lectura. Si ya existe y es idéntica, no vuelvas a escribirla. Ante contenido distinto o un hueco mayor, conserva las dos versiones y pide conciliación. Una nota de Teams no sustituye al contrato.

Fija los IDs de ejecución obligatorios antes de examinar los resultados. Pásalos en `required_runs` cuando la decisión dependa de varias pruebas. Una ejecución favorable de otro corte no cubre el requisito. Si hay dos veredictos incompatibles para el mismo ID y vínculo, informa primero el conflicto aunque otra entrada sea inválida. Sin lista explícita, el ejemplo solo revisa los registros recibidos y no acredita cobertura. `draft_only` nunca significa aceptación, permiso de envío ni cierre.

## Cambios en dependencias

Una misma revisión del consumidor puede tener evidencia obsoleta si cambió una entrada. Al retomar, contrasta el mapa vigente de IDs de productores y versiones con el registrado al ejecutar esa validación. Pasa ambos mapas en `required_inputs` y `observed_inputs`. Si falta un mapa, cambia una clave o no coincide su versión, devuelve `recheck`. Con ambos mapas omitidos, la comprobación anterior no acredita vigencia de dependencias. Un conflicto explícito conserva prioridad sobre una revisión pendiente.

Al pausar un ticket conserva su versión, el mínimo trabajo pendiente y el motivo. Una nueva prioridad de negocio no convierte una prueba fallida o ausente en una entrega aprobada.

## Resultados incompatibles

Antes de deduplicar, compara resultado y vínculo completo. Cada resultado identifica ejecución, vínculo y estado. El vínculo ordena ticket, contrato, revisión del registro, candidato, corte y dominio. Si un mismo evento trae veredictos incompatibles, conserva las dos referencias y reconcilia en origen. La última nota no resuelve el conflicto. Si el ID está vacío o contiene espacios exteriores, vuelve a comprobar la fuente.

Ejemplo local de [assess](scripts/decision.py) con datos sintéticos. El resultado esperado es `conflict`.

```json
{"binding":["T","c","r","b","s","d"],"results":[["x",["T","c","r","b","s","d"],"pass"],["x",["T","c","r","b","s","d"],"fail"]]}
```
