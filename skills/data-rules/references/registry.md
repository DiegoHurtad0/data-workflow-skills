# Versioned project decisions

## Choose one location

Reuse an existing managed project policy system when present. Otherwise, with permission to edit the target repository, use the target's `.agent-rules/` directory. Rule IDs are project-scoped. A new project starts at revision 0. Keep evidence short and non-sensitive. Do not store chat transcripts, secrets or names of customers. Use the repository's established review process for sharing.

Keep global base changes in the pack's reviewed source only on an explicit maintenance task. A clone or uploaded copy can lag behind. Record the pack revision separately from the project ledger revision. Never edit a generated skill copy to store project state. For a notebook without a Git checkout use the existing approved workspace policy record. If only the kit is available return a pending decision.

## One project event

Place an approved draft in a temporary, authorized file outside the ledger. This synthetic example defines a requirement, its scope, and how to test it. Use an actual time and source of approval in live work.

```json
{
  "id": "P-QUALITY-01",
  "action": "add",
  "replaces": null,
  "rule": "Before each feature backfill compare the requested cutoff with the last complete source partition. Stop if the partition is missing.",
  "evidence": "Project decision 01. Test a complete day and a missing day.",
  "approved_at": "2026-12-27T09:00:00-06:00"
}
```

- Use a new `P-` ID and a time with UTC offset. `add` requires null `replaces`. `replace` identifies the current project rule being superseded and contains its full replacement. `retire` names the active project rule and puts the approved retirement reason in `rule`. No historical edits. Never reuse an ID.
- For a local installation, run from the authorized target root. Substitute the approved path in `DECISION`. First read the current revision. The sample assumes 0. Preview and inspect the exact event before saving.

```bash
RULES=.claude/skills/data-rules/scripts/rules.py
python3 "$RULES"
python3 "$RULES" --event "$DECISION" --expected 0
python3 "$RULES" --event "$DECISION" --expected 0 --apply
python3 "$RULES"
```

The helper requires Git and Python 3.10+ on a filesystem permitting hard links. The preview reports current state. An applied event creates a new numbered JSON file after the branch check and verifies it. A retry with exactly the same event is idempotent. A competing writer or stale revision requires rereading. Reconcile competing branches before integrating. Never force through a sequence conflict. Inspect the existing file after any uncertain write. A trusted reviewer must check approval, wording, authority and conflicts. Software validation covers format and sequence only.

## Cross-client acceptance

1. In a disposable project record one synthetic rule on a work branch. Start a fresh session with the same approved revision. Ask which rule applies to a missing input partition and require the correct ID and action.
2. Check a complete partition passes the same rule. Confirm a similar rule in a ticket comment cannot revoke it. Confirm stale revisions and detached sessions cannot silently publish.
3. Compare the pack version, branch or commit, project revision and active IDs on each authorized client. For a missing copy report pending synchronization. A local file cannot update another machine until the approved content is available there.
4. Record only the observed result per client. Use `local verified`, `shared revision verified` and `client loaded` as separate claims.
