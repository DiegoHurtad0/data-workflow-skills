# Flow metrics: definitions, coverage and evidence

## Contents

- Run offline
- Input contract, schema version 1
- Coverage is part of every conclusion
- Output definitions
- Reconciliation before reporting
- Primary references

Use native Linear **Time in status** and Jira reporting first when they answer the question. Use this script when combining tracker history with the local ticket dossier, checking evidence or producing a reproducible daily. Do not rebuild a dashboard before identifying an unmet need.

## Run offline

```bash
python3 scripts/flow_metrics.py normalized-history.json --output metrics.json
python3 -m unittest discover -s scripts -p 'test_flow_metrics.py' -v
```

Input `-` reads JSON from stdin. The script uses Python's standard library, makes no network requests, reads no credentials, and never reads the current clock. `snapshot.observed_at` is the authoritative calculation cutoff. Invalid input produces JSON on stderr and exit status `2`.

## Input contract, schema version 1

The normalizer supplies:

```json
{
  "schema_version": 1,
  "identity": {"system": "linear", "workspace": "workspace-id", "issue_id": "stable-id", "key": "DS-123"},
  "created_at": "2026-12-01T15:00:00Z",
  "snapshot": {"observed_at": "2026-12-03T15:00:00Z", "status_id": "review", "status_name": "Review"},
  "history": {
    "coverage": "complete",
    "covered_from": "2026-12-01T15:00:00Z",
    "covered_until": "2026-12-03T15:00:00Z",
    "extracted_at": "2026-12-03T15:00:00Z",
    "pagination_complete": true,
    "gaps": [],
    "method": "linear_state_history"
  },
  "status_intervals": [
    {"id": "s1", "state_id": "queue", "state_name": "Ready", "start": "2026-12-01T15:00:00Z", "end": "2026-12-02T15:00:00Z"},
    {"id": "s2", "state_id": "working", "state_name": "In progress", "start": "2026-12-02T15:00:00Z", "end": "2026-12-03T12:00:00Z"},
    {"id": "s3", "state_id": "review", "state_name": "Review", "start": "2026-12-03T12:00:00Z", "end": null}
  ],
  "rules": {
    "version": "team-workflow-v1",
    "delivery_state_ids": ["accepted"],
    "cancelled_state_ids": ["cancelled", "duplicate"],
    "work_start_state_ids": ["working"],
    "active_state_ids": ["working", "review"]
  }
}
```

All four rule arrays must be explicit. They contain stable IDs, never inferred English status names. Empty arrays are allowed when intentionally configured. Delivery/cancelled IDs must be disjoint; neither can also be an active/work-start ID. The rules version identifies the team's measurement contract; retain the full rules with the source file.

The reserved version `unconfigured` means mappings are unknown. In that case, keep creation/current-state ages and time per state, but report lifecycle, lead/cycle/work-item age, and selected active elapsed time as unknown. Empty default mappings must never masquerade as zero work or absence of delivery.

History methods normally are `jira_changelog`, `linear_state_history`, `manual_event_log`, `snapshots`, or `unavailable`. A snapshot-only or unavailable history must contain no inferred status intervals. `covered_from` and `covered_until` may be null when unknown. Gaps are objects such as `{"reason":"missing_page","start":"...","end":"..."}`; bounds are optional. Historical state names may be null after deletion; retain the IDs.

Intervals are half-open `[start,end)`. `end:null` means a genuinely open interval, not an unknown end. Only the final status interval may be open, and its state must match the snapshot. Zero-duration transitions are allowed when the source preserves their order; retain that order for equal start times. Identical duplicate interval IDs are deduplicated; conflicting duplicates, status overlaps, negative durations, naive timestamps, and intervals outside creation/cutoff fail validation.

An open interval must have source coverage through `snapshot.observed_at`. Bound stale intervals at their actual source cutoff; an unchanged snapshot status alone cannot prove no intervening re-entry.

## Coverage is part of every conclusion

`complete` requires all source pages, explicit coverage from creation through the cutoff, no declared gaps, and continuous status intervals starting at creation and ending in the current open interval. Contradictory complete claims fail rather than silently becoming exact numbers. The script validates the normalized claim; only the adapter can verify the original source pages.

With `partial` history, accumulated durations are **observed lower bounds**. Full lead time, full cycle time, first/latest historical completion and reopen counts remain unknown. The current state age can still be exact if a real open interval proves its entry timestamp. A missing current interval means unknown age, even if `updated_at` is available.

With `unavailable` history, metrics requiring transitions are unknown, not zero. A known creation timestamp still supports elapsed time since creation. A missing value is JSON `null` with an explanation. A value of zero is used only when the supplied evidence and declared selection actually support it, or as an explicitly documented blocked-interval count.

These are **calendar hours**, calculated in UTC and rounded to six decimals. Weekends, nights and holidays count. Business-hour metrics require a separate explicit calendar and are not implemented. Present dates in the user's display timezone without altering the durations.

## Output definitions

| Output | Meaning |
| --- | --- |
| `creation_age` | Cutoff minus recorded creation, including time after closure. This is not open-work age. |
| `current_state_age` | Cutoff minus the evidenced entry into the current open interval. |
| `total_per_state` | Sum of every evidenced interval for each state ID, including all re-entries. Partial coverage means a lower bound. |
| `lead_time.first_completion` | Creation to the first entry into a configured delivery category. |
| `lead_time.latest_completion` | Creation to the latest historical entry into a configured delivery category. A reopened ticket can have this historical value while currently open. |
| `cycle_time.first_completion` | First declared work-start entry to first delivery. No declared start means unknown, not zero. |
| `cycle_time.latest_completion` | First declared work-start entry to latest delivery. Includes closed periods between deliveries; inspect episodes for separate cycles. |
| `work_item_age` | Only for currently open work with complete history: cutoff minus first declared work-start entry. Includes closed periods before reopening. |
| `active_state_elapsed` | Sum of elapsed time inside configured active states. Waiting within those states remains included. It is never human effort or billable time. |
| `blocked.documented_union_hours` | Union of supplied blocked intervals, without double-counting overlap. This describes documented blocking, not proof that every blockage was recorded. |

`lifecycle.episodes` records creation, reopening after delivery, resumption after cancellation, and terminal reclassification. Each episode retains its own first declared work start, delivery/cancellation and cycle duration. Moving between two configured delivery states does not count as reopening or another completion. Cancellation and duplicates are terminal outcomes but are not delivery. A later cancellation-to-open transition is separately identified as resumption after cancellation.

Do not add `active_state_elapsed` and blocked duration: they may overlap. Do not equate a board column with hours worked. Actual effort requires explicit worklogs; `updatedAt` is not `status_since`, and file modification times do not prove a tracker transition.

Optional `blocked_intervals` use `{id,start,end}` and the same aware timestamps. Absent means unknown; present `[]` means zero documented intervals, not proof of zero actual blocking. Overlap between blocked intervals is permitted and unioned. Their coverage is not assumed to match status-history coverage.

## Reconciliation before reporting

1. Verify source pagination/backfill and preserve source record IDs.
2. Match the last evidenced state with the snapshot and flag contradictions.
3. Use the same cutoff and rules version when comparing runs.
4. Keep native tracker definitions alongside custom definitions; similarly named cycle-time metrics can differ.
5. Distinguish recorded completion from stakeholder acceptance. Configure delivery IDs to match the agreed team workflow; do not silently reinterpret a tracker state as acceptance.

## Primary references

- [Linear native Time in status](https://linear.app/changelog/2026-01-29-time-in-status).
- [Linear official GraphQL schema](https://raw.githubusercontent.com/linear/linear/master/packages/sdk/src/schema.graphql): `Issue.stateHistory`, `IssueStateSpan`, and resettable current lifecycle timestamps.
- [Linear pagination](https://linear.app/developers/pagination).
- [Jira REST issue changelogs](https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-issues/).
- [Atlassian Rovo MCP supported tools](https://developer.atlassian.com/cloud/rovo-mcp/guides/supported-tools/): discover `listJiraIssueChangelogs` when available.
- [Jira Control Chart](https://support.atlassian.com/jira-software-cloud/docs/view-and-understand-the-control-chart): selected statuses and reopened work affect its definition.
- [Linear Insights](https://linear.app/docs/insights): native lead/cycle definitions.

Documentation researched on 2026-12-06. These scripts operate solely on supplied normalized evidence and do not claim to have read any live workspace.
