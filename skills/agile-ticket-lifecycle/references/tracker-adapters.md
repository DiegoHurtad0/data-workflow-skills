# Tracker adapters and offline export contract

## Contents

- Discover access and retrieve evidence
- Export envelope
- Jira changelog pages
- Linear native state spans
- Normalize and inspect coverage
- Reconcile proposed writes
- Primary references

## Discover access and retrieve evidence

1. Identify the exact workspace, immutable issue ID and current human-facing key. Use Jira's issue ID or Linear's issue UUID for joins; retain keys as aliases when a ticket moves.
2. Discover the connected official MCP's actual tool schemas and pagination fields. Prefer it for supported reads and writes. Preserve the user's standing authorization and scope; do not request it again for each permitted read.
3. Obtain a current issue snapshot, status definitions and history. For Jira Cloud, inspect whether `listJiraIssueChangelogs` is exposed. Available *transitions* describe permitted future changes, not past events. For Linear, inspect whether the connection exposes `issue.stateHistory`; do not assume every MCP surfaces every GraphQL field.
4. When the MCP cannot supply the required history, use the official REST/GraphQL API through access already available for the task. Actual sign-in, plan or permission constraints are real blockers; a missing optional reviewer field is not. If access is unavailable, continue with local evidence and label tracker coverage accordingly.
5. Follow every continuation until the source reports completion. Save each request offset/cursor with its unmodified response page. Record any source filter, retention limit, failed page or visibility restriction. Do not declare complete history when one of these leaves its coverage uncertain.
6. Capture a coherent snapshot and extraction cutoff. Recheck source revision, status and pagination totals after collection; if the issue changed during collection, refresh the affected evidence or retain partial coverage. `updatedAt` may detect concurrent changes, but is never a transition timestamp.

Keep raw exports as evidence in the authorized ticket workspace. Do not put credentials or private exports into the skill package. The normalizer below is offline: it reads saved JSON and does not connect, authenticate, change a ticket or schedule work.

Reuse native Linear Time in status or Jira reports when they answer the question. Reconcile filters and definitions before comparing their numbers with this skill. Analytics availability can depend on the workspace plan and access.

## Select the input

A native export has `export_version: 1` and actual request and response
pages. A limited Linear MCP observation uses the separate mode below. Both
go to `normalize_history.py`. Normalized history already has `schema_version: 1`,
`snapshot`, `history`, `status_intervals` and `rules`. Pass it directly to
`flow_metrics.py`. Ticket v1 has a contract and ticket revision and belongs
to `ticket_store.py`. Never change a discriminator to bypass a failed check.

## Linear MCP observations without page evidence

Use the Linear issue metadata below with `export_version: 1`, `system: linear`,
stable workspace and issue IDs, `source_transport: mcp`, `source_authority: tracker`,
`source_ref` and the snapshot's `observed_at`. Keep `stateHistory` as an array
of observed spans. Supply `history.extracted_at` and the actual history
cutoff `history.observed_through` when spans exist. The latter cannot exceed
the snapshot observation or extraction. Supply `history.limitations` as a list
of strings, `history.gaps` when known and `history.mapping_ref` only for
independently sourced, configured state mappings. Preserve raw observations
outside the package. Do not fabricate creation or occurrence dates.

Each span needs a stable state ID (`stateId` or nested `state.id`), exact
`startedAt` and explicit `endedAt` (null when observed open). Retain native
span IDs if present. Otherwise the normalizer derives a local correlation
key from workspace, issue, state and UTC start and marks `id_origin` as
`derived`. This does not authenticate the row. Identical repeats collapse.
Contradictions, overlaps, an unsupported complete declaration and native
page fields in this mode fail validation. Absent rows mean unavailable history.
No read can establish page completeness in this mode. For compatibility
`pagination_complete: false` means proof absent and `pagination_evidence:
unverifiable` records why. Never supply fictitious terminal pages.

The age of a consistent open state observed through the snapshot cutoff can
be exact. A stale open interval is bounded at its own cutoff. The last end
then records the observation limit, not an observed transition. Per-state
totals are lower bounds. Lifecycle counts and cycle times stay unknown.
Unverified mappings cannot produce active-time estimates. Missing creation
time belongs in the ticket snapshot until exact history inputs are available.

## Native export envelope

Use `export_version: 1`. JSON timestamps must include a timezone; original timestamp strings and source IDs are retained. Do not substitute today's date or a file modification time for missing source data.

| Field | Contract |
|---|---|
| `system` | `jira` or `linear`. |
| `workspace` | Stable workspace/cloud identity, not just a team display name. |
| `issue` | Issue metadata described for each adapter below, captured at `observed_at`. |
| `observed_at` | Timestamp when the issue's current status was observed. |
| `history.coverage` | Exporter's explicit `complete`, `partial` or `unavailable` assessment. The script can downgrade it. |
| `history.covered_from` | Start of the claimed history window; null for unavailable. |
| `history.covered_until` | End of the claimed history window, no later than `observed_at` or `extracted_at`; null for unavailable. |
| `history.extracted_at` | Actual extraction timestamp; required even for an unavailable-history snapshot. |
| `history.gaps` | Optional array of `{reason, start?, end?}` for source restrictions or known omissions. |
| `pages` | Captured request/response pairs; no pages when history is unavailable. |
| `rules` | Versioned state-ID mappings. Omitted mappings become empty with version `unconfigured`; this means unknown workflow semantics, not proof that no states represent work, delivery or cancellation. |
| `blocked_intervals` | Optional documented `{id,start,end}` intervals, with explicit null end if still open. Absence means unknown, not zero. Overlaps are allowed for the downstream union calculation. |

The output uses the shared normalized schema: `schema_version`, `identity`, `created_at`, `snapshot`, `history`, `status_intervals`, optional `blocked_intervals`, and `rules`. `snapshot` comes from the captured issue metadata, not a guessed final history row. `history.pagination_complete` is computed from page evidence; a supplied true flag cannot override missing pages.

Keep `rules.version: "unconfigured"` until the team's mappings are known. State-by-state elapsed time can still be reported from verified intervals, but lifecycle classification and active-work/delivery metrics remain unknown. Do not report zero active time or label the ticket open merely because its mappings are empty. Once configured, supply all four arrays explicitly with a meaningful version; empty arrays then express an intentional workflow rule.

## Jira changelog pages

Collect the dedicated Jira Cloud endpoint `GET /rest/api/3/issue/{issueIdOrKey}/changelog`, using its oldest-first ordering. Put its page under `response` unchanged. The supported page shape has `startAt`, `total`, `isLast` and `values`. An issue expansion containing only a truncated `changelog.histories`, or a transitions list, is not this export format.

Example with one status change:

```json
{
  "export_version": 1,
  "system": "jira",
  "workspace": "example-cloud-id",
  "issue": {
    "id": "10001",
    "key": "DEMO-1",
    "fields": {
      "created": "2026-11-01T09:00:00-06:00",
      "status": {"id": "doing", "name": "In Progress"}
    }
  },
  "observed_at": "2026-11-03T09:00:00-06:00",
  "history": {
    "coverage": "complete",
    "covered_from": "2026-11-01T09:00:00-06:00",
    "covered_until": "2026-11-03T09:00:00-06:00",
    "extracted_at": "2026-11-03T09:01:00-06:00"
  },
  "pages": [{
    "request": {"startAt": 0, "maxResults": 100},
    "response": {
      "startAt": 0, "maxResults": 100, "total": 1, "isLast": true,
      "values": [{
        "id": "50001", "created": "2026-11-02T09:00:00-06:00",
        "items": [{"fieldId": "status", "field": "status",
          "from": "todo", "fromString": "To Do",
          "to": "doing", "toString": "In Progress"}]
      }]
    }
  }],
  "rules": {"version": "team-workflow-1", "delivery_state_ids": ["done"],
    "cancelled_state_ids": ["cancelled"], "work_start_state_ids": ["doing"],
    "active_state_ids": ["doing"]}
}
```

Use real status IDs in actual exports. The example's IDs are synthetic.

- Reconstruct changes only from items with `fieldId: "status"`. Preserve changelog order, timestamp precision, `from`/`to` IDs and available historical names. A status-like item missing `fieldId` is rejected rather than silently treated as evidence of no changes.
- Derive the initial state from the first transition's `from` only when the page sequence is complete, the exporter claims coverage from creation and no source gap was declared. A complete empty changelog can establish a constant state through the current snapshot. A snapshot alone cannot.
- Give derived intervals stable IDs `jira:<changelog-id>:<item-index>`; the proven creation interval uses `jira:initial:<issue-id>`. Preserve repeated visits and zero-duration intervals at equal timestamps.
- Check contiguous offset ranges from zero through the consistent total, including a coherent terminal page. Deduplicate identical page retries. Reject conflicting copies, overlapping ranges, changed totals and repeated changelog IDs at different source positions.
- With missing pages, retain intervals only within contiguous captured runs. End an unfinished run at its last captured changelog timestamp, not at the next run or current snapshot. A captured terminal suffix can establish a real current-state start even when earlier history is partial.

## Linear native state spans

Read the current issue's `id`, `identifier`, `createdAt` and `state { id name }`. Retrieve `stateHistory` nodes including `id`, `stateId`, `state { name }`, `startedAt`, `endedAt`, and `pageInfo { hasNextPage endCursor }`. Discover the current GraphQL schema before composing a live query.

Use the common envelope above with `system: "linear"` and replace `issue` and `pages` with shapes like these:

```json
{
  "issue": {
    "id": "9a1bdf73-47d0-48d5-aa56-9d10c89e30e1", "identifier": "DEMO-1",
    "createdAt": "2026-11-01T09:00:00-06:00",
    "state": {"id": "doing", "name": "In Progress"}
  },
  "pages": [{
    "request": {"after": null, "first": 100},
    "response": {
      "nodes": [
        {"id": "span-a", "stateId": "todo", "state": {"name": "To Do"},
          "startedAt": "2026-11-01T09:00:00-06:00",
          "endedAt": "2026-11-02T09:00:00-06:00"},
        {"id": "span-b", "stateId": "doing", "state": {"name": "In Progress"},
          "startedAt": "2026-11-02T09:00:00-06:00", "endedAt": null}
      ],
      "pageInfo": {"hasNextPage": false, "endCursor": "cursor-b"}
    }
  }]
}
```

Retain the issue UUID and native span IDs; use `identifier` as the display alias. Missing/deleted status names stay null. Require an explicit `endedAt`, even when null. Each later `request.after` must equal its predecessor's `endCursor`; the first must explicitly be null. Check the chain reaches `hasNextPage: false`, without cycles or disconnected pages. Identical page retries are idempotent. Conflicting copies fail; a repeated native span across different pages downgrades pagination confidence.

Native spans are self-contained evidence: a missing page does not invalidate the timestamps of spans that were retrieved. Sort them chronologically, retain re-entry and check overlaps/gaps. Do not fabricate a span for a missing initial or current state. An open source span from an older history cutoff is bounded by that cutoff and marked partial; it is not asserted to have remained open until the newer snapshot.

## Normalize and inspect coverage

Run from the installed skill directory, supplying paths in the authorized ticket workspace:

```bash
python3 scripts/normalize_history.py --input /absolute/path/export.json --output /absolute/path/normalized.json
python3 scripts/flow_metrics.py /absolute/path/normalized.json --output /absolute/path/flow-metrics.json
```

Both scripts support standard input/output using `-`. The normalizer exits 0 for a valid normalized result, including explicitly partial/unavailable results; exit 0 does not mean complete coverage. Invalid or contradictory input exits 2 with a concise error and does not replace an existing output. The source export cannot be the output path.

Read `history.coverage`, `pagination_complete`, `gaps` and the intervals before reporting exact metrics. Complete requires verified pagination, coverage from creation through the snapshot, contiguous intervals, and a proven open interval matching the current status. Bounds on partial output enclose retained intervals; gaps still exist within those bounds. Pagination checks establish consistency of the supplied export, not its authenticity or the absence of source-side retention/access restrictions.

The normalizer never treats calendar elapsed time as labor effort. Use [metrics.md](metrics.md) for metric definitions, cancellation handling, reopened episodes and documented blocking time. With no history, preserve the snapshot, emit no status intervals and continue with the ticket's other evidence.

## Reconcile proposed writes

Keep the official observed state separate from local delivery evidence and a proposed tracker change. A local checked box or successful synthetic test is not itself a tracker transition or stakeholder acceptance.

For an already-authorized update, refresh the issue and applicable transition/status IDs, apply only the intended fields, then read back and record the resulting source revision. Use available revision/conditional-write mechanisms; if the source changed and the intended edit conflicts, reconcile that concrete conflict instead of overwriting newer work. Store an idempotency reference for comments or updates where supported, and do not retry an uncertain write blindly.

If the change is not yet authorized, save a concrete pending edit with issue identity, expected source revision, proposed values and supporting evidence. Continue other authorized work. Do not silently publish updates to chat/email or create new business commitments.

## Primary references

- [Atlassian Rovo MCP supported tools](https://developer.atlassian.com/cloud/rovo-mcp/guides/supported-tools/).
- [Jira Cloud REST API v3 issues and changelog](https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-issues/).
- [Linear MCP](https://linear.app/docs/mcp), [pagination](https://linear.app/developers/pagination), and [public SDK GraphQL schema](https://github.com/linear/linear/blob/master/packages/sdk/src/schema.graphql).
- [Linear Time in status](https://linear.app/changelog/2026-01-29-time-in-status).

These references describe integration contracts. Discover the tools and source capabilities available at execution time; this offline implementation does not validate a live account, plan or deployment.
