# Offline references · Python 3.10+

All six JSON blocks below are synthetic. Copy each block to the indicated file in a disposable private directory outside the repository, or run the repository tests which extract these blocks directly. Call [check.py](../scripts/check.py) from the skill folder with the full paths to the chosen fixture files. The script reads small local JSON files and prints a summary. It never connects to Databricks, edits data or resolves evidence URLs. Use de-identified samples only. Prepare any real evidence in the authorized system. No new infrastructure or dependencies are required.

## 1 · Historical availability · lookup.json

```json
{
  "lookback_seconds": 7200,
  "features": [
    {"id":"v1","entity":"A","effective":"2025-01-01T09:00:00Z","available":"2025-01-01T09:03:00Z","value":7},
    {"id":"v2","entity":"A","effective":"2025-01-01T09:55:00Z","available":"2025-01-01T10:07:00Z","value":9}
  ],
  "predictions": [
    {"id":"p1","entity":"A","at":"2025-01-01T10:00:00Z","observed_id":"v2","observed_value":9},
    {"id":"p2","entity":"A","at":"2025-01-01T10:08:00Z","observed_id":"v2","observed_value":9}
  ]
}
```

`python3 scripts/check.py lookup /path/to/lookup.json` should FAIL. The first prediction should see v1 and 7. The second should see v2 and 9. Change only the first observed pair to v1 and 7 for a passing control.

This small oracle models a **single past-event feature** ordered by descending effective time then descending first usable time. Inclusive endpoints, UTC normalization, nullable values, one stable string ID per source version and one per prediction. A null lookback means no age limit. A null observed_id means no selected row. A matching row with null value keeps its ID. Exact type and value comparison is deliberate. A tie at both times blocks this reference. For composite keys use a validated collision-free representation. This is a linear scan per prediction, intended for small fixtures. It does not implement aggregations, tombstones, delayed deletion, forward-known events, inference defaults, provider-specific TTL or real Feature Store execution.

## 2 · Training cutoff · split.json

```json
{
  "fit_at":"2025-01-10T00:00:00Z",
  "unseen_entities":true,
  "train":[{"id":"x","entity":"A","at":"2025-01-05T00:00:00Z","features_at":"2025-01-04T01:00:00Z","label_at":"2025-01-11T00:00:00Z"}],
  "validation":[{"id":"y","entity":"B","at":"2025-01-12T00:00:00Z","features_at":"2025-01-11T00:00:00Z"}]
}
```

`python3 scripts/check.py split /path/to/split.json` should FAIL because the training label arrived after fitting. Run once per time-ordered fold. Train timestamps must precede fit, and validation timestamps must be at or after fit. Use the latest actual feature availability consumed per example, before imputation. Set unseen_entities only for a genuinely disjoint entity design. This check cannot inspect preprocessing or prove the input manifest is truthful.

## 3 · Paired forecasts · forecast.json

Use `by_horizon` to compare errors pooled over individual prediction rows for each horizon. `by_slice` preserves all horizon-segment pairs and the overall result. Never average segment means without accounting for support. These are descriptive metrics. A supplied decision rule still needs to be checked.

```json
{
  "expected_ids":["p1","p2","p3"],
  "points":[
    {"id":"p1","segment":"large","horizon":"1d","actual":10,"baseline":8,"candidate":10},
    {"id":"p2","segment":"large","horizon":"1d","actual":10,"baseline":8,"candidate":10},
    {"id":"p3","segment":"small","horizon":"7d","actual":10,"baseline":10,"candidate":13}
  ]
}
```

`python3 scripts/check.py forecast /path/to/forecast.json` is DESCRIPTIVE. The unweighted overall MAE improves from 4/3 to 1, but the small seven-day cell deteriorates from 0 to 3. Bias is prediction minus actual. The overall row has null horizon and segment. Freeze IDs independently at the intended grain before computing results. A missing, repeated or unexpected point blocks comparison. This helper does not estimate uncertainty, check paired forecast origins or judge acceptability.

## 4 · Frozen decision plan · plan.json

```json
{
  "agreement":"AC-1/v1","revision":"review-1","candidate":"synthetic-code-B","snapshot":"fixture-1",
  "required":{"AC1/domain-a/calculation":"synthetic","AC1/domain-b/final":"runtime"}
}
```

## 5 · Evidence · report.json

```json
{
  "agreement":"AC-1/v1","revision":"review-1","candidate":"synthetic-code-B","snapshot":"fixture-1",
  "checks":[
    {"id":"AC1/domain-a/calculation","status":"PASS","level":"synthetic","expected":"count 2","observed":"count 2","evidence":"example fixture row 1","inspected":true}
  ],
  "risks":[]
}
```

`python3 scripts/check.py gate /path/to/report.json --plan /path/to/plan.json` should be BLOCKED with one of two checks satisfied. Freeze the plan in the authoritative environment prior to the run. Keep it separate from the candidate report. Explicitly bind a criterion, domain and stage to each check. Allowed levels are static, synthetic, runtime and operational, with exact matching. The tool never promotes evidence across levels.

Include all unresolved or accepted findings in risks. Each risk requires id, severity (P0–P3), state (confirmed, unresolved, accepted), evidence, owner, condition and acceptance. For a confirmed or unresolved finding use null where a field does not apply. Accepted lower-severity findings need explicit nonempty fields. A P0/P1 cannot be waived through this helper. Validate the actual sources, provenance, independence, residual risks and truth of the report before using its output. A dishonest or incomplete input can still produce an invalid decision. Common empty markers in English and Spanish are treated as gaps, including `NOT_RUN`, `pendiente` and `sin evidencia`. Use explicit statements such as `expected stored null` when absence itself is a measured value. Never pad a placeholder just to pass validation. No evidence links are dereferenced. A static-only plan can pass only a static claim. This is not a release authority.

Exit codes · 0 for PASS, PASS_SCOPED or DESCRIPTIVE, 1 for FAIL, 2 for BLOCKED or invalid input, 3 for PASS_WITH_CONDITIONS. Always inspect status. A descriptive exit zero does not approve a forecast. Empty expected populations need a separate explicit empty-cohort test. Invalid input blocks evaluation. Missing data is not a confirmed product defect.


## 6 · Aligned serving comparison · parity.json

```json
{
  "expected_ids":["request-1/feature-a"],
  "pairs":[{
    "id":"request-1/feature-a",
    "reference":{"entity":"A","feature":"a","definition":"r2","published_version":"batch-7","request_at":"2025-01-01T10:00:00Z","present":true,"value":7},
    "served":{"entity":"A","feature":"a","definition":"r2","published_version":"batch-7","request_at":"2025-01-01T10:00:00Z","present":true,"value":9}
  }]
}
```

`python3 scripts/check.py parity /path/to/parity.json` should FAIL. Build reference values independently from the version published for the same request. Use one ID per request-feature pair, authorized pseudonyms and raw pre-imputation scalar values. Missing, null, zero and false are distinct. This helper requires exact equality including JSON scalar types. For approximate continuous values, compare using the approved tolerance separately. Here unaligned versions, keys or clocks prevent a parity verdict for those pairs. Investigate whether misrouting or stale publication is itself a contract breach. The helper cannot certify input provenance, lookup order or the absence of overrides.
