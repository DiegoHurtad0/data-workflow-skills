---
name: data-memory
description: "Recover a project's prior structure, preserve verified decisions and incremental findings across chats or agents, and avoid duplicate ticket histories or stale assumptions. Recuperar historial y contexto del proyecto, reanudar desde el último registro y guardar decisiones."
---

# Project continuity

Apply [data-rules](../data-rules/SKILL.md) first. Keep durable instructions in the approved rules registry. Link the revision here. Preserve the existing feature registry as the primary source for feature definitions.

1. Locate the existing approved map, glossary, portfolio and linked ticket before creating anything. Read the latest verified revision, relevant decisions and unresolved operation status. Check them against current code and ticket scope. A missing connector is an access gap. Treat Teams notes as user-supplied historical context only.
2. Keep reusable project knowledge separate from ticket history. Stable code structure, definitions and decision references belong in the approved project map. Keep official state in Jira, code in the corporate repository, runtime evidence in the governed workspace and minimal references in the private record. Never store work records, raw data, customer names, tokens, exports or chat transcripts in this skills repository.
3. Use the project's existing system of record. If Agile Ticket Lifecycle is active, update via its own ticket writer with the current revision. Do not hand-edit its state or create a parallel ledger. Use workspace + stable issue ID to reconcile key changes. Link cross-project work to one ticket. For a project lacking a map, [project.md](assets/project.md) describes a small first record.
4. On each meaningful session, compare current findings to the last observation. Classify each as verified, reported, proposed, contradicted or unresolved. Retain source, revision, cutoff, responsible role and timestamp with zone. Record what changed, decision rationale, evidence links, one next action and invalidated assumptions. Keep prior decisions and refer to superseded entries explicitly.
5. Only write under an existing grant for the named approved location. One record writer rereads its revision before saving, reconciles competing updates and verifies the result. Replaying the same ID with the same contents is a no-op. Refuse conflicting payloads. Without access return a small proposed patch and label it unsaved. A skills link never authorizes storage.
6. When a project lacks a history system, [journal.py](scripts/journal.py) offers optional local JSON revision records in a separate, pre-existing private project directory outside both checkouts. Read [usage](assets/journal.md). This journal tracks project observations only. For a Markdown-only workspace append rows to the existing project map instead. Pick one authoritative log.

Return the observed revision, verified delta, limits and next action. On resume do the smallest source refresh that could invalidate the next step, then continue within the task scope.
