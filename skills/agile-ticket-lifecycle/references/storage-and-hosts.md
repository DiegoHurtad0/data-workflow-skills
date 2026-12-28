# Durable records and host integration

## Contents

- [Choose the workspace](#choose-the-workspace)
- [Record contract](#record-contract)
- [Update a record](#update-a-record)
- [Daily manifest](#daily-manifest)
- [Coding agents](#coding-agents)
- [Failure recovery](#failure-recovery)

## Choose the workspace

Start with the project's own index and instructions. For an established research coordinator, read the project index, its operating guide, portfolio, and relevant ticket page before structural changes. Preserve separate research and product-code directories when present.

Attach records beside existing ticket material or in a linked subdirectory. A small record contains `state.json`, `ticket.md`, and `handoff.md`; put exports/evidence links nearby as needed. Retain the existing master portfolio.

Use `state.json` for machine fields and evidence/event IDs. Keep narrative context in `ticket.md`, referencing its state revision and contract version. Expose and reconcile disagreements instead of silently choosing a convenient version. Metrics and dailies are derived artifacts.

Persist live records through the project's established Git, document store, or shared folder, outside this skill. An inaccessible local path is an integration to perform there, not a file already updated.

## Record contract

`ticket_store.py init` creates schema version 1. All timestamps require a timezone. Its `created_at` means **local record creation**, not tracker creation; tracker creation lives in the imported history/snapshot.

| Field | Responsibility |
|---|---|
| `record_id` | Immutable local UUID for new records. Legacy records may have no local UUID |
| `identity` | Stable system/workspace/issue ID; changing human key becomes an alias |
| `revision` | Optimistic write revision managed by the script |
| `contract` | Versioned scope, source, deliverables, criteria, applicable DoD |
| `proposed_contract` | Optional suggestions that do not replace an agreement |
| `contract_history` | Prior contracts preserved by the script |
| `criterion_checks` | Criterion ID, contract version, status, evidence IDs |
| `done_checks` | DoD checks keyed by ID with version and evidence/exception |
| `deliverable_checks` | Required output checks keyed by stable deliverable ID, using the DoD check shape |
| Four assessments | Independent work/evidence/outcome/acceptance fields |
| `acceptance_contract_version` | Version covered by an acceptance decision or a determination that acceptance is unnecessary |
| `tracker_snapshot` | Latest sourced official observation and time; null means unavailable |
| `tracker_history` | Prior observations preserved by the store on replacement |
| `legacy_refs` | Optional append-only pointers to earlier records with another structure |
| `evidence` | Append-only claim sources/versions; corrections use `supersedes` |
| `events` | Append-only source events with occurrence/observation times |
| `checklist`, `decisions` | Actions versus sourced decisions |
| `next_action` | Action, owner, expected result |
| `pending_remote_changes` | Draft, authorized, uncertain, confirmed, or rejected operations |

**Authority.** Use the stable `identity.system`, `workspace`, `issue_id` tuple for matching. Keep the visible `key` and prior aliases separate. A new snapshot needs `source_ref` and `observed_at`. Supply the team's `status_id`, `status` or `status_name`, `updated_at`, `project_ref`, `relation_refs` and official `contract_ref` when available. Keep compact references only. A changed observation must be later and must preserve or advance any known update time. Supply `is_closed` only when evidenced by the source. A name alone leaves that field unknown. The view always reports freshness unknown. Linear remains authoritative for its records.

**Terms.** Use `source_kind: agreement` and a revision-specific `source` for confirmed terms. A proposed contract may identify `source_kind` as `proposal` or `inference`. Keep a suggested amendment with its own source under `proposed_contract`, and interpretations as strings in `inferences`. Changes require an explicit agreement and version increment. Put exclusions in `out_of_scope` and concise string lists in `risks`, `open_questions` and `science_refs` inside the contract. The latter point to authoritative plans such as Principal Intelligence Engineering records. Do not duplicate the scientific protocol. Record current dependencies separately, versioning any that change the agreed scope.

**Requirements.** Use `{id, text}` for each deliverable and DoD item. Deliverables default to required. Set `required: false` only under the agreement. An optional `required_level` on a criterion, deliverable or DoD item matches each cited artifact exactly. Levels are descriptive. Use explicit empty lists for confirmed absence of requirements. Legacy free-text deliverables remain unassessed until identified in a revised agreement. Supply blockers as text or objects with `summary`, optional `owner`, `criterion_ids` and `blocks_closure` (default true). List only active blockers. A dependency or open question alone does not imply a veto. Preserve the next executable step as `{action, owner, expected_result}` in `next_action`.

An agreed contract requires `source`, `problem`, `goal`, and `scope`. Criteria are `{id, text, verification}`; add specific evidence requirements when needed. An explicit user instruction is a valid source. Contract changes require version + 1 and `change_note`, including the first proposed-to-agreed update. Old checks remain tied to their old version.

Checks use `{id, contract_version, status, evidence_ids}` with status `pending`, `met`, `not_met`, or `not_applicable`. Every criterion and DoD check must reference an integer version from 1 through the current agreement. Earlier checks stay historical. Met needs current evidence. A not-applicable exception needs `reason` and `source_ref` for its agreement. Set `contract.outcome_required: true` only when an evaluated outcome is part of the contract.

Mechanical readiness requires `work_status: completed`. For a first agreement, the store can bind a legacy unversioned decision to that agreement. After an amendment, record `acceptance_contract_version` explicitly for `accepted` or `not_required` once the current agreement supports it. Renewed acceptance requires a fresh, nonblank `acceptance_source` identifying the applicable decision. Preserve prior decisions in the decision log. If applicability is unknown, keep closure unresolved.

**Local recommendation.** Use `ready_for_closure`, not the legacy structural flag. Record `outcome_contract_version` when the contract requires an outcome. An inconclusive or unfavorable result can fulfill it. Specify `contract.acceptance_required` only when known. For acceptance, append a decision with `id`, `kind`, `summary`, `source_ref`, `contract_version` and optional `evidence_ids`. Use `accepted`, `rejected`, `pending` or `not_required` for acceptance decisions. The latest one in append order must support the state and source. A current agreement explicitly waiving acceptance can support `not_required` directly. A required review cannot be waived by editing the assessment. Use other kinds such as `scope_pending` for separate decisions. After observed reopening, reconcile the cause. A sourced `reopen_review` decision must identify the reviewed version and the specific opening via `snapshot_ref` and `snapshot_observed_at` before recommending closure again. Amend the agreement if needed.

`readiness` explains each condition as `satisfied`, `pending` or `unknown`. `technical_progress` groups criterion IDs by status and lists outstanding required outputs. Exceptions stay distinct from satisfied criteria. Work in review or completed can be ready for review when the technical conditions hold. A pending decision then yields `awaiting_acceptance`. Closure also requires completed work, an applicable decision or waiver, and reconciliation of any reopening. `officially_closed` reflects only the last explicit observation and can disagree with the recommendation. `handoff` adds the current agreement, proposals, decision log, source pointers, next action and revision. Both commands are read-only. Resolve reference paths relative to the record or the project's documented source root.

Keep `contract.criteria`, `criterion_checks`, `evidence`, `events` and `decisions` as explicit lists, even when empty. For a legacy omission, inspect the source first, preserve a copy, and supply the recovered lists in a separate revision-checked candidate. Use an empty list only for a confirmed empty collection. Repair out-of-range checks under the old scope before amending the agreement. Never advance a contract to legitimize a future check.

Evidence example (illustrative):

```json
{
  "id": "ev-001",
  "source_ref": "runs/example-run/summary.md",
  "artifact_version": "run-example-v1",
  "producer": "fixture-runner",
  "occurred_at": "2026-12-04T14:30:00Z",
  "contract_version": 2,
  "retrievable": true,
  "applicable": true,
  "observed_at": "2026-12-04T15:00:00Z",
  "level": "synthetic",
  "summary": "The calculation matched the expected synthetic fixture.",
  "data_as_of": "2026-12-04T00:00:00Z",
  "population": "Synthetic test cases",
  "verification": "inspected"
}
```

Events use `{id, source_id, source_event_id, occurred_at, observed_at, kind, summary, evidence_ids}`. Add `meaning` for significance/limit and a shared `result_key` when sources describe the **same version of one accomplishment**. Use a new key for a changed result. `kind: progress` requires evidence; use `observation` for an unverified note. User reports can link to the attributed report with verification `reported`.

The evidence summary is the supported claim. Record origin and occurrence separately from observation. Omit unknown fields. For positive closure use current-version, directly inspected, applicable and retrievable evidence with known producer and occurrence. A reference never authenticates a source. These are recorded observations and the utility never opens artifacts. Confirm retrieval in the authorized workspace. For later inspection append a new ID with `supersedes` pointing to the report, relink affected checks and append a distinct progress event. Keep old observations and decisions in their original order.

Preserve source IDs and observation times on re-fetch. Give genuinely newly discovered old events the actual first observation time. Append corrections instead of editing old evidence/events/decisions. Superseded evidence cannot satisfy current met checks. Artifact truth and adequacy still require inspection.

### Authority, acquisition and verification

For new evidence and official snapshots, record the producer in `producer`
when known and describe the source with three independent fields.

| Field | Meaning | Values |
|---|---|---|
| `source_authority` | Who can establish the specific fact | `tracker`, `human`, `artifact`, `unknown` |
| `acquisition_channel` | How this material was obtained | `tracker`, `export`, `slack`, `conversation`, `local`, `unknown` |
| `verification` | What the reader actually checked | `reported`, `inspected`, `unknown` |

For an inspected tracker notice in Slack use `tracker`, `slack`, `inspected`
on the evidence and link an observation event by evidence ID. Use the source
event ID, exact occurrence and observation times only when available. If
occurrence is unknown, keep the dated observation in evidence without
inventing an event timestamp. The handoff exposes `events` and
`evidence_roles`. A historical event never refreshes the official snapshot
or consumes a delivery result key. A person describing the same notice is
a human report, even if the message itself was inspected. To record inspection
of an attached artifact, add a separate artifact entry with its own version,
claim, source and retrieval status. Preserve the report.

For a typed `tracker_snapshot` use `tracker` authority, `tracker` or `export`
channel and `inspected` verification. An export observation retains its actual
cutoff. No source becomes authoritative merely because of its path. Existing
v1 entries without the added fields keep their previous behavior. Review
their provenance before reuse. A partial declaration, a report or a notice
cannot supply technical delivery evidence. Explicit stakeholder decisions
remain in the versioned decision log.

### Earlier records

Keep earlier files intact. After matching stable identity, add a pointer
such as `{"id":"L1","source_ref":"notes.md","format":"markdown","revision":"r7"}`
to `legacy_refs`. Omit revision if unknown. Do not embed the file. A later
revision gets a new pointer ID. Evidence may name a known `legacy_ref_id`
while keeping its own source, authority, channel and verification. The store
never follows the pointer or copies fields from another format. A broken
reference, ambiguous match or disagreement needs reconciliation in the
authorized workspace. A link cannot establish retrieval or approval.

## Exchange fields in v1

Use `snapshot_version: 1` inside new official snapshots. Stable system,
workspace and issue ID are inherited from the ticket. Repeated identities
must match. Use `source_transport` mcp, api or export alongside the inspected
tracker provenance above. Supply source reference and observation time.
Preserve available key, team_id, project_ref, parent_ref, assignee_ref,
status_id, status, is_closed, numeric priority, comment_count, relation_refs,
created_at, started_at, completed_at, updated_at, source_revision, extracted_at,
history_coverage and limitations. Omit missing fields. Use `availability`
to identify absent fields as `unknown`, `unavailable` or `not_applicable`.
Never set both a value and a missing-value label. The derived `field_states`
also distinguishes observed values (including zero) from missing fields.
Retain earlier observations. Reconcile stale reads, simultaneous conflicts,
changed values at the same revision or changed creation timestamps before
any replacement. Updates and status labels do not set the start of work.

- `person_aliases` is an append-only list of links with id, source_ref,
  observed_at, confirmed true and identities containing system, workspace
  and user_id. Use explicit confirmation only. Names never establish identity.
- `work_evidence_ids` selects dated work evidence. The handoff separates
  the earliest applicable inspected work from tracker creation and tracker
  start. A separate `operational_start` has at, observed_at, source_ref and
  quality confirmed. Preserve unknown starts. Never infer them from mtime.
- Each `discrepancies` entry has id, field and conflicting observations with
  source (official, reported, local), value, source_ref and observed_at.
  Append a separate id, resolves (earlier ID), resolution, source_ref and
  observed_at. The resolution does not write to the tracker.
- The read commands accept `--as-of` with a timezone-aware timestamp.
  Default validation uses UTC now. Evidence observed or extracted later
  than this cutoff fails review. This is an availability check, not a
  reconstruction of older revisions. Store future commitments as scheduled
  events observed today. They never count as delivered progress.
- Unknown historical top-level fields appear under `unknown_fields` and
  survive unchanged. For new information use namespaced objects such as
  `extensions.example.review` represented by `{"extensions":{"example.review":{}}}`.
  Extensions do not create authority. Malformed recognized fields need review.
- Use the [operation journal](offline-operations.md) for pending actions.
  A legacy entry is never a portable execution grant.

## Update a record

Read the latest state, copy it to a separate candidate, and invoke `update --expected-revision N`. Do not edit `state.json` in place. The script rejects stale revisions, stable identity changes, and altered append-only entries. An exclusive writer lock and atomic JSON replacement keep state/evidence/events together.

Use one coordinating writer per ticket and workers that provide deltas. Local locks protect only cooperating processes on the same filesystem, not disconnected machines or cloud replicas. Reconcile versions before merging. Keep linked Markdown current in the same session; arbitrary Markdown edits are not transactional.

Do not auto-transition the tracker from `mechanical_readiness: true`. It checks recorded links and decisions, not model efficacy or artifact truth.

## Daily manifest

Replace the illustrative IDs, paths, and times in `assets/daily-manifest.json`. Ticket paths may be absolute or relative to the manifest. Source IDs match their events; `through` is a successful observation cutoff, not the newest event time.

- Set `success: true` only after complete retrieval for the required scope and successful persistence.
- Set `success: false` and `reason` on failure. Keep its checkpoint; other successful sources may advance.
- Keep `as_of` at or after every successful cutoff. Display defaults to `America/Mexico_City`.
- The first run considers unseen available observations as a baseline. Prepare a narrower scope explicitly if requested; never assume 24 hours.
- The renderer scans unseen persisted IDs even when occurrence dates are older. It deduplicates source events and explicitly correlated result keys.
- For schema v1 the event source's successful `through` is the inclusive cutoff for all evidence it cites. If any reference was observed later, the event and its result key remain unseen until eligible. A replacement affects the earlier evidence only from the replacement's observation time.
- Reports and observations retain attribution without consuming the shared result key. Only progress events can consume it. Unscoped legacy progress without verification keeps the historical daily behavior and displays the missing verification mode. This does not establish inspection for closure.
- An identical retry requires both `last_report.evidence_cutoff_policy: 1` and `last_report.evidence_report_policy: 3`. Policy 3 includes extraction cutoffs and scheduled events. Preserve earlier reports and replay separately from the checkpoint preceding the affected run with a new output path. Historical keys already consumed cannot be reconstructed from the latest checkpoint alone.
- Use a new filename for changed runs. An identical retry returns the previous report. Generated/reviewed/communicated are separate, without adding a permission requirement.

Refine the draft speech while preserving facts/provenance. Save a reviewed derivative instead of modifying a generated file protected by its checkpoint digest.

## Coding agents

Keep one canonical skill package and one shared ticket-record workspace. For a requested local installation, use the host's supported locations:

- Codex: `.agents/skills/agile-ticket-lifecycle` per project or `~/.agents/skills/agile-ticket-lifecycle` per user.
- Claude Code: `.claude/skills/agile-ticket-lifecycle` per project or `~/.claude/skills/agile-ticket-lifecycle` per user.
- GitHub Copilot: `.github/skills/agile-ticket-lifecycle` per project or `~/.copilot/skills/agile-ticket-lifecycle` per user in supported local clients. A cloud agent needs the package in its accessible repository/environment; a local personal copy is not automatically available there.

Copilot CLI also discovers `.agents/skills` and `.claude/skills` at project scope. Several same-named copies can therefore be visible at once. Prefer one intentional installation per client context and inspect discovery; do not assume precedence or deduplication.

Use symlinks only when the host/platform actually discovers them; otherwise maintain generated copies with an identified canonical version. Never claim installation on a user's machine from installation in another environment.

Add a small pointer to existing `AGENTS.md` and `CLAUDE.md` when useful and authorized: read coordinator, ticket contract, state and handoff; preserve authority and revision checks; save delta and next action. Do not paste the whole skill or overwrite current instructions.

A chat without filesystem access can prepare a structured update/handoff but cannot claim canonical files changed. A snapshot-only chat must identify its version and reconcile before writing. Do not assume coding agents share context, paths, credentials, or tools.

## Failure recovery

- Revision conflict: reread and merge the intended delta while preserving both agents' evidence.
- Existing lock: inspect host/PID and verify the writer stopped before removing a stale lock.
- Report saved but checkpoint failed: retry the same manifest/output; deterministic output permits recovery.
- Uncertain remote write: query its target before retrying; a timeout does not prove failure.
- Missing history/schema mismatch: retain payload/coverage errors, report unknown metrics, and repair using current official documentation.

## Primary host references

- [Agent Skills specification](https://agentskills.io/specification)
- [Codex skills](https://developers.openai.com/codex/skills)
- [Claude Code skills](https://code.claude.com/docs/en/skills)
- [GitHub Copilot CLI skills](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-skills)

*Public edition adapted for use across workspaces.*
