# Stakeholder register v1

This optional companion is independent of ticket schema v1. Use [operator guidance](stakeholders.md) for interpretation and storage. All names below are JSON fields. Unlisted fields, duplicate object keys at CLI intake, invalid relationships and incompatible evidence fail the batch. Use UTF-8 and immutable opaque identifiers. A compact synthetic first batch follows.

```json
{
  "version": 1,
  "at": "2026-12-16T12:00:00Z",
  "coverage": [
    {"id":"thread","system":"forum","workspace":"demo","conversation_ref":"topic","start":"2026-12-15T00:00:00Z","through":"2026-12-16T12:00:00Z","status":"complete"}
  ],
  "refs": [
    {"id":"m","source_id":"thread","source_ref":"ref-a","native_id":"msg1","actor_id":"peer","source_authority":"human","acquisition_channel":"conversation","verification":"reported","precision":"exact","occurred_at":"2026-12-16T10:00:00Z","observed_at":"2026-12-16T11:00:00Z"}
  ],
  "changes": [
    {"id":"event1","expected":0,"item":{"id":"me","kind":"stakeholder","state":"active","anchor":"author-a","refs":["m"],"summary":"Operator","next_action":"Review"}},
    {"id":"event2","expected":0,"item":{"id":"peer","kind":"stakeholder","state":"active","anchor":"author-b","refs":["m"],"summary":"Reviewer","next_action":"Review"}},
    {"id":"event3","expected":0,"item":{"id":"r","kind":"request","state":"open","anchor":"compare","refs":["m"],"from_id":"peer","to_id":"me","summary":"Compare two rules","next_action":"Confirm scope"}}
  ]
}
```

## Input and scope

- An operation is a reviewed batch. `operation` and `attempt` come from the CLI envelope. `at` is a nondecreasing execution time. Use exact ISO instants with seconds and zone for execution, observation and coverage. `expected` on the CLI is the current register revision. Start at zero.
- `coverage` is nonempty. Its stable `id` binds one unique `system, workspace, conversation_ref` scope. `start` and `through` are inclusive retrieval boundaries no later than `at`. `status` is `complete`, `partial` or `unavailable`. Each observation references a declared, available source. Replays and late replies can have earlier occurrence times.
- `refs` is a list of immutable minimized observations with the example's fields. `native_id` and `actor_id` are optional. Use a stable host-side mapping for non-native occurrences. `source_ref` is an opaque pointer. Retain authority, acquisition channel and verification from the ticket evidence contract. Human statements stay reported even when the communication was inspected. Tracker notices can support historical events. Use a supplied ticket snapshot for official fields.
- `precision` selects exactly one representation. `exact` uses `occurred_at` no later than `observed_at`. `date` uses a local calendar `day`. `derived` uses `derived_at`. `unknown` omits all three. Only exact occurrences feed date buckets and age. Optional `supersedes` identifies an earlier observation from the same source and native ID or fallback reference. Replacing an exact time with a weaker one is rejected. Preserve weaker independent observations. Update affected items explicitly with live evidence.
- Identifiers use 1–80 ASCII letters, digits, dots, underscores and hyphens, starting with a letter or digit. Summaries, next actions, missing information and reasons are single-line neutral labels up to 160 characters. Use the allowlist in `stakeholder_model.clean`. Never supply raw content or credentials.

## Changes

Each change has a stable event `id`, the item's `expected` revision (zero for a new entity), a full `item` and a required `reason` on actual edits. Preserve the entity `id`, `kind`, `anchor` and first reference across revisions. Use a semantic fragment anchor independent of list order. The first reference preserves origin. Keep current supporting references, with the most relevant occurrence last. An explicit statement uses `attestation` for timing. The source event ID, observation ID, entity ID, batch ID, attempt ID and content hash serve different purposes. A new event cannot silently overwrite a stale item. An exact event replay has no effect.

Every item requires `id, kind, state, anchor, refs, summary, next_action`. The nonempty `refs` array contains unique evidence IDs. Optional `missing` names information still needed. `from_id`, `to_id` and `reviewer_id` refer to stakeholders. `related` lists other non-person entities and supports reverse traversal. Link each delivery directly to the requests, commitments, deliverables and scope it covers. Scope checking uses direct edges. `replaces` points to a same-kind item marked superseded in the same final graph. Chains must be acyclic and unambiguous.

| Kind | State | Meaning and additional fields |
|---|---|---|
| stakeholder | active, inactive | Optional `alias_id` points to an independently confirmed person link. The operator must validate the pointer. No automatic name merge. |
| request | open, addressed, withdrawn, superseded | Sender requests work from the recipient. |
| suggestion / proposal | suggested / proposed, withdrawn | Sender and recipient. No assignment or promise. |
| commitment | inferred, confirmed, fulfilled_reported, withdrawn, superseded | Sender is the proposed or explicit owner. Recipient is the beneficiary. Confirmed and fulfilled reports require an attributable statement. |
| question | unanswered, answered, withdrawn | Sender asks the recipient. |
| decision | pending, decided, withdrawn, superseded | Sender proposes or decides. Use recipient for the missing decision maker. Decided requires an attributable statement. |
| dependency | open, resolved, withdrawn | Link directly to affected entities. |
| deliverable | planned, produced, withdrawn | Expected output, separate from its transmission. |
| delivery | reported, verified, withdrawn, superseded | Sender and recipient. Verification requires an inspected artifact. Name the reviewer if known. |
| acceptance | accepted, rejected, withdrawn, superseded | `from_id` must be the designated reviewer. Cite `delivery_id` and positive `delivery_revision`. Active verdicts need an explicit attributable statement. |
| follow_up | planned, completed, withdrawn | Sender and recipient. No send operation. |
| work_item | open, blocked, completed, withdrawn, superseded | May span tickets. Completion does not imply ticket readiness. |

Use `attestation` to point to a human reference in `refs` whose `actor_id` is the sender. An edited explicit agreement needs a new statement for changed terms. A verdict is bound to the delivery revision and direct linked work revisions at review. A later change invalidates applicability. Preserve prior decisions. Require an explicit fresh decision for reapproval. Reject conflicting active verdicts.

`mentioned_date` is informational. `promised_date` applies to explicit commitments and `agreed_date` to scoped requests, work items, deliverables or explicit commitments. Use YYYY-MM-DD. A confirmed commitment is overdue only after the agreed date, or the promised date in its absence, in the chosen timezone. Neither field updates the tracker.

`tickets` and `possible_tickets` hold disjoint lists of `{system,workspace,issue_id}`. Only confirmed links enter the reverse index. A `claimed_status_id` requires exactly one confirmed target. Compare it with the latest supplied v1 observation. `tracking` may be `consider`, `defer` or `discard` on work entities. Discard requires `discard_reason`. An `administrative_reason` is limited to withdrawn or completed work items with ticket links.

## Reconciliation

Compare immutable origins, weak anchors, normalized summaries and lexical similarity within a kind. A similarity ratio of 0.82 is a review heuristic, not a confidence estimate. Ambiguous records remain distinct, visible and excluded from confirmed obligations. To distinguish a previously flagged pair, append `distinctions` to a batch as an array of `{pair:["id1","id2"],reason,ref}` reviewed against the evidence. A change of revision reopens the check. If one is a duplicate, explicitly withdraw or supersede it with a reason and preserve both histories. Never merge on a title, display name, identical text or absence in a subsequent read.

A complete interval must overlap the prior checkpoint, or reach the first declared window start when there is no checkpoint. Gaps, partial or unavailable reads, outstanding imprecise references and unresolved candidates hold the cursor. Re-reading older windows never decreases it. A source absent from a run receives no advancement. Retain the overlap and revisit old threads. A cursor is evidence of reported retrieval coverage, never a filter on message time.

## Recovery

One process owns the local directory. Use its physical path, mode 0700 and private regular files. A writer takes an exclusive `.lock` and checks revisions before changing the log. A failed invocation can still have committed if the head replacement already occurred. Read the register first. Replaying the same operation and normalized batch returns the original revision. A different payload for that ID fails. An idempotent retry returns its attempt ID without appending a new event.

If a process died with a lock, inspect its owner and rule out an active writer before a responsible operator archives the stale lock outside the dedicated directory. Keep a private backup of all files. Do not edit or truncate the log by hand. After checking the directory, run the explicit recovery locally.

```sh
python3 -B "$SKILL_DIR/scripts/stakeholder_register.py" recover "$REGISTER" --storage-reviewed
```

The head verifies the committed revision and stores the final canonical line. Recovery reconstructs a missing or prefix-truncated final line, or removes one validated uncommitted successor, after replaying the full committed chain. It saves the original bytes in a private quarantine file. Review the operation ID and retry omitted work explicitly. Any internal corruption, incompatible tail, missing head for an existing log or damaged head requires a verified matching backup. Preserve the incident copy and restore to a separate private directory. Compare revision, operations, evidence and checkpoints before resuming. Checksums cannot authenticate malicious rewrites or detect rollback of both files together.

*Public edition adapted for use across workspaces.*
