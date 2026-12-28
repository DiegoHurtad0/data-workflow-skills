# Daily updates and handoffs

## Build the evidence window

1. Read the existing coordinator/index and identify the active tickets, audience, and last useful daily. Reuse that portfolio; do not create a parallel one.
2. Use the configured timezone for displayed dates; default to `America/Mexico_City` for this skill unless the user specifies another. Preserve timezone-aware source timestamps for calculations.
3. Read each source from its own last successfully persisted checkpoint through the current observation cutoff. Include missed days and weekends as needed; do not replace this window with a fixed 24-hour filter.
4. Gather relevant tracker events, local progress, commits, analysis outputs, experiment runs, and user reports. Keep source provenance and distinguish event time from observation time.
5. Deduplicate by stable source event ID and artifact/run revision where available. Correlate cross-source references to the same accomplishment; a commit, comment, and handoff may describe one result.
6. Compare findings with the agreed contract and prior daily. Report completed work, new evidence, decisions, changed risks, and next actions. Do not infer completed technical work from a status change alone.
7. Preserve discrepancies between tracker state and local assessment. Identify which source is stale or unverified when known; otherwise state the conflict without choosing a convenient version.

## Persist checkpoints safely

Use `scripts/daily_report.py` as directed by the core skill for source-specific observation checkpoints and event deduplication. Keep the generated report separate from remote publication or message delivery.

- Advance a source checkpoint only after its retrieved events and coverage have been persisted successfully. An unavailable source retains its last good checkpoint.
- Record the daily's source cutoffs and coverage with the generated artifact. Distinguish a generated daily from one reviewed or communicated by the user; generation is not delivery.
- On retry, deduplicate overlap rather than dropping late-arriving events. Use the source-specific `observed_at` watermark or equivalent observation cursor; report late evidence with its actual event date rather than calling it newly completed work.
- Record first-run history as a baseline when no previous checkpoint exists. Label what period was examined; do not describe all historic accomplishments as yesterday's work.
- If only a partial source window is available, say so. Never substitute `updatedAt` for a status-transition timestamp or claim complete history from an unverified snapshot.
- If no new evidence appears, say “No new progress found in the refreshed sources.” Missing or stale evidence does not establish inactivity.
- Keep pending or uncertain remote writes visible. Do not retry an uncertain comment or update blindly; reconcile its outcome first.

## Produce an actionable daily

Lead with the main priority and any decision the user needs to make. Then use one compact row per active ticket:

| Ticket | Verified change | Meaning or limit | Next action | Blocker or decision |
|---|---|---|---|---|
| Identifier | Result since the previous cutoff, with evidence link | Why it matters; relevant uncertainty | Action + owner + expected result | Only a real dependency or required choice |

Include source freshness near the table when it affects confidence. Place detailed evidence links outside the spoken text. Do not pad the report with unchanged tickets; list them briefly when portfolio coverage matters.

Separate a true blocker from a question, risk, or wait. Name the blocked operation, what would unblock it, and useful work that can continue. Honor already granted authorization within its scope; do not manufacture a new approval step.

## Write the speech

Use the requested audience's language; default to concise Spanish. Aim for roughly 20–40 seconds per ticket, adapting to the user's requested length. Lead with the result, then its significance or limitation, next action, and a decision if needed.

Use concrete verbs and natural wording. Avoid raw file paths, implementation trivia, invented dates, and claims such as “validated” without the relevant evidence level. Do not announce an unagreed commitment as a promise.

Pattern:

> “En [ticket] completé [resultado]. Esto permite [utilidad]. Queda [límite relevante]. El siguiente paso es [acción]. Necesito [decisión concreta], si aplica.”

The following examples are illustrative; replace them with verified ticket facts before use.

**Progress with an evidence limit:**

> “En DS-101 dejé lista la comparación de señales y comprobé el cálculo con datos sintéticos. Ya podemos revisar que el flujo funciona, pero todavía falta evaluar su utilidad con datos reales. Hoy avanzaré con esa evaluación y documentaré qué resultados permiten tomar una decisión.”

**Completed research with a negative result:**

> “En DS-102 terminé la evaluación acordada. La señal no mejoró el baseline en la población analizada. Dejé los resultados reproducibles y la recomendación de no avanzar con esta variante. El entregable de investigación está completo; la decisión pendiente es si exploramos una hipótesis diferente.”

**Partial source coverage:**

> “En DS-103 tengo confirmado el ajuste de la consulta y su resultado. No pude actualizar el historial del tracker, así que su estado oficial sigue sin verificar. El siguiente paso es reconciliar ese registro; mientras tanto puedo continuar con la revisión de las métricas.”

**No newly observed work:**

> “En DS-104 no encontré nuevos avances en las fuentes actualizadas desde el último corte. La siguiente acción registrada sigue siendo revisar la cohorte. Antes de cambiar el plan, revisaré si hay resultados recientes que todavía no estén documentados.”

Prepare messages as drafts unless sending is already authorized. A skill does not run itself every morning; use an available scheduler only when that recurring execution is requested and configured.

## Leave a compact handoff

Use `assets/handoff.md` after a meaningful session or before transferring work to another agent. Prefer links and deltas to copied ticket histories.

1. Point to the existing coordinator, ticket contract/version, machine state, and evidence index. Retain the established research/development directory roles.
2. State the verified delta and the four assessments: work, evidence, outcome, acceptance. Include the official status's source and freshness.
3. Name the next executable action, expected result, owner, relevant constraints, and unresolved decisions. Carry forward existing authorization with its scope and source; never represent broader permission than was given.
4. Record required refreshes, stale sources, concurrency ownership/revision, and pending remote operations. State uncertain outcomes explicitly.
5. Let the next agent resume from canonical references. Prepare a minimal pointer or delta for the existing coordinator. Write to the coordinator or portfolio only when explicitly requested or delegated; do not fork it or repeat the full contract.

Treat user-reported work as attributed evidence. If it conflicts with another source, preserve both until reconciled. Do not erase a decision merely because another agent cannot retrieve its original chat.

## Primary references

- [Scrum Guide: Daily Scrum](https://scrumguides.org/scrum-guide.html#daily-scrum): inspect progress and produce an actionable plan; no fixed three-question script is required.
- [Kanban Guide](https://kanbanguides.org/the-kanban-guide/): manage active work, impediments, and explicitly defined flow.
