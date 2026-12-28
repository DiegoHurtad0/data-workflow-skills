# Planning and reconciling tracker operations offline

The scripts validate records. They contain no connector, credentials, message
sender or retry mechanism. Only the designated connected operator may perform
specific authorized actions. A valid JSON document never grants
access or authenticates a person.

## Choose one authoritative journal

For a single existing issue use `pending_remote_changes` in the ticket v1
record and its revision-checked update. The operation target must match the
ticket. For pre-creation, related requests or cross-transport duplicate checks,
use one separate shared file with `journal_version: 1`, `revision` and
`pending_remote_changes`. Reference its path and IDs from the ticket handoff.
Avoid duplicating live operations in both places. One coordinator serializes
changes. Copies on separate machines need explicit reconciliation.

Run by script path from the root of an authorized workspace. Use a fresh
journal path for the first record at revision zero.

```sh
python3 -B "$SKILL_DIR/scripts/operation_log.py" journal.json --record operation.json --expected-revision 0
python3 -B "$SKILL_DIR/scripts/operation_log.py" journal.json
```

The first command records a local draft or one appended event on an existing
operation. Supply the entire operation object. The second only reads. Each
successful write acquires the file lock and atomically advances the revision.
Read the latest revision after any conflict. Store records outside the skill.
Keep sensitive content and preimages within the authorized private workspace.

## Intent and authority

Use `operation_log.draft(id, intent)` then `advance(previous, event)` to
construct candidates in memory. Persist every step via `record(path, revision,
operation)` or the ticket store. `summary(operations)` independently replays
the journal. Both IDs and the order of earlier events are immutable.
Each operation has `operation_version: 1`, `id`, `intent`, `digest`,
`events` and derived `status`. The digest is SHA-256 over UTF-8 JSON of
the array containing ID and intent, sorted keys, compact separators and
unescaped Unicode. It binds the exact approved content. It is not a signature.

An intent contains `system`, `workspace`, `type`, `changes`, nonempty
`evidence_refs` and optional `group_id`. Use one group per composite action.
Existing issues also require stable `issue_id` and `before`. A tracker read
contains `workspace`, `issue_id`, `source_ref`, `observed_at`, the observed
`fields`, `source_authority: tracker`, `verification: inspected`, and
`acquisition_channel` equal to tracker or export. Include the source
`revision` and `extracted_at` if available. For actual dispatch obtain a
fresh authoritative read. Use a version precondition when exposed. An
updated timestamp alone cannot prevent a concurrent write.

| Type | Intent and independent verification |
|---|---|
| create_issue | Linear workspace, title and proposed fields. Search before dispatch. Confirm the exact result ID and reread every intended field. |
| update_issue | Only changed title, description, labels, priority, assignee_id, project_id, team_id, parent_id or due_date. Record their preimages and other fields needing protection. |
| transition, close, reopen | Only the explicit team-specific status_id. Confirm its meaning and permitted transition externally. Never infer the workflow from a label. |
| add_comment, reply_comment | Body only. For a reply include parent_id and its observed comment. Read relevant comments as objects with id, body and optional parent_id. Require one new matching ID, exact body and parent plus preservation of earlier comments. |
| link_related | Add related_ids to the existing list, with matching capability. |
| slack_create | A versioned message request, described below. |

For labels use `modes.labels: add` with the intended additions. For descriptions
use `modes.description: patch` and a unique `{find, replace}` in changes.
The attempt's preflight lists demonstrated capabilities such as `labels.add`,
`related_ids.add` and `description.patch`. Without that capability stop.
Where only a complete replacement is possible, prepare a separate, explicitly
authorized `replace` intent containing the full proposed value, compare the
entire earlier collection or text and preserve unrelated parts. Never infer
support for replacement or safe atomic writes from a connector description.
Review the actual diff before dispatch. A no-op is cancelled locally.
A mixed change set containing unchanged fields must be minimized first.

## Lifecycle

All events have `kind` and timezone-aware `at`. Store references to the
actual authorization and observations. The lifecycle validates local evidence
of events and never initiates the external action.

1. A draft has no events. Bind an `authorized` event to the actual decision
   via `source_ref`, exact operation `digest` and `scope(intent)` (system,
   workspace, type, target ID and field names). A changed target, payload or
   request revision needs a fresh draft and approval. Cancel, reject or
   supersede an unattempted plan with its reason.
2. Re-read immediately before execution. Verify identity, previous values,
   capabilities and revision. Stop on differences. Record an `attempted`
   event with a distinct `attempt_id` and `preflight` read after approval.
   A persisted attempt reserves this operation. After interruption inspect
   the destination before deciding whether anything was sent. Do not send
   again based solely on absence of a response.
3. Record `uncertain` and a reason for a timeout. For a definite refusal
   after an ordinary Linear attempt, `rejected` requires a sourced negative
   receipt with matching `attempt_id`, `applied: false` and reason. A timeout
   or an empty search does not prove refusal.
4. Supply a `readback` event with the actual `result` read. Include
   `result_id` for direct creation or comments. Verify changed fields and
   all unaffected fields captured in the preimage. Partial observations
   remain open. Preserve earlier matches and append later evidence. Never
   re-execute a confirmed step. A group with mixed success displays
   `partially_completed`. A compensating action needs independent review
   and authorization. Remote reversal is not guaranteed.

Legacy entries remain non-actionable and immutable on normal updates. A legacy
`sent_unknown` blocks fresh approvals and attempts in that journal. Reconcile
the original target separately with the operator and retain the original
record. There is no automatic conversion of old authorizations or receipts.

## Slack request with one or more proposed issues

1. Identify the correct Slack workspace, channel, thread, durable source
   message and request. Record the specific revision of the initiating
   message. Distinguish an initiating message from the separately authorized
   bot mention. A thread alone is never a request ID.
2. Set `system: slack`, the Slack `workspace` and `linear_workspace`.
   Under `changes` supply `channel_ref`, `thread_ref`, `message_ref`,
   `request_id`, positive `request_revision`, `proposed_content`,
   `intended_count` and `issues`. Each proposed issue has a distinct `id`
   (local slot) and `attributes` including the proposed title. Capture expected
   team and assignment where relevant. Record generated fields separately
   when observed. Never assume the bot will preserve the proposal.
3. For both creation paths, search the tracker and inspect the local journal
   for earlier results, unresolved attempts and duplicate candidates. A
   preflight search has tracker provenance, workspace, time, `matches: []`
   and `query_digest` computed by `digest(intent["changes"])`. This records
   a search claim, not its completeness. Stop on a possible match. To
   reconcile existing issues without requesting creation, use a distinct
   `link_only: true` request. This path cannot be authorized or attempted.
4. Only a connected operator with specific authority can send a mention in
   the intended thread. A delivered message does not establish issue creation.
   Keep uncertainty after silence or ambiguous results. Do not resend the
   request to obtain missing issues.
5. For `readback` use `observations`, each carrying the destination workspace,
   issue ID, source and observation time, `request_id`, `request_revision`,
   `message_ref`, `correlation_ref` and matched `slot_id` when known. Correlate
   using evidence independent of title similarity. A Slack notice remains a
   candidate. An inspected tracker read with fields can arrive first. Missing
   attributes remain unknown. Several requests may independently link to an
   existing issue. Distinct messages in one thread remain distinct requests.
6. Review pending slots, unexpected outputs, duplicate candidates and generated
   differences. Subsequent `readback` events may append `decisions` with
   `issue_id`, `source_ref`, `reason` and `action`. Use `exclude` only for an
   evidenced unrelated result and `accept_difference` with the exact differing
   `fields` only after a sourced decision. This never deletes or edits issues.
   Partial success persists. Reconcile earlier attempts before any amendment.
   Supersede an unattempted revision before recording a higher one.

Local comparisons use exact intent keys for comments and normalized titles
in a Linear workspace for creation candidates. Edited titles, simultaneous
writers on separate replicas or incomplete searches can elude matching.
Shared titles may also flag distinct work. Stop and review possible collisions.
These controls neither guarantee remote idempotency nor prove delivery.

*Public edition adapted for use across workspaces.*
