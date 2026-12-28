# Feature Store QA

Use this procedure for an engineered feature, training set, historical join, materialization, serving path or replay. Record which platform and client version are actually in use. A table called a feature store may just be a daily SQL snapshot. Never infer its semantics from the name.

## Map the contract per feature family

Record logical name, owner, consumer decision, entity key types and order, expected grain, source and feature timestamps, time zone, aggregation bounds, refresh policy, SLA source, missing-value treatment, retention, materialization path and serving mode. Trace raw events → versioned transformations → offline table or view → training lookup → model inputs → batch or online consumption. Record the exact code, model signature, lookup configuration and table versions at each transition. Separate an existing table from a freshly rebuilt one.

### Four times that can disagree

| Time | What it establishes |
|---|---|
| Event or effective time | When the business event applies |
| First usable time for this version | When the required sources, corrected value and computation were actually available to the intended reader |
| Prediction timestamp | The instant the consumer had to decide |
| Label availability | When a training outcome became observable and sufficiently mature for fitting |

Track publication watermark separately if a consumer reads a replica. Ingest time alone can precede transformation and publication. A historical replay needs the version known then, including earlier pre-correction values, not an overwritten latest row. Absent availability history is an evidence gap. Do not claim leakage safety from a single event timestamp.

## Test matrix

Select checks against the actual contract. Freeze applicable gates before examining results.

| ID | Failure to detect | Independent verification |
|---|---|---|
| FS01 | Entity collision or hidden fanout | Check nulls and duplicates on the declared table key, including time for time series. Verify composite order, casts, leading zeros, tenant boundary and unmatched keys. Primary keys in Unity Catalog are informational. |
| FS02 | Wrong historical value | For each prediction row select the latest eligible version for the same entity using the agreed temporal ordering. Compare selected IDs, value and match state. Preserve repeated predictions for an entity by prediction ID. |
| FS03 | Late arrival, correction or backfill leakage | Hold event time fixed. Move first usable time just beyond prediction. Future revisions must leave past predictions unchanged. Verify retraining uses the intended historical source versions. |
| FS04 | Boundary error | Derive lower and upper inclusivity from the contract. Test exactly at each edge, one source precision unit either side, day rollover, UTC offset and local daylight changes if relevant. Confirm timestamp type, rounding and session timezone. |
| FS05 | Non-deterministic ties | Supply two candidate rows with equal effective and usable times. Require a documented unique final ordering or block. An arbitrary ID sort is not a business rule. Test input order invariance. |
| FS06 | Silent fallback | Compare no entity, entity with no prior state, expired state, an explicit null, zero, false and a default. Assert both value and presence. Verify the point at which imputations are fit or applied. |
| FS07 | Stale or partial materialization | Compare source version, maximum event and usable time, watermark, partition coverage and publication timestamps per domain. Inspect skip-if-exists branches and late data. A global maximum can mask a stale shard. |
| FS08 | Changed history on retry | Replay a fixed microbatch twice in isolation. Compare per-key rows and values, totals, deleted keys and run status. Reconcile incremental and full outputs at the same cutoff. Cover corrections, out-of-order updates and retractions when supported. |
| FS09 | Training/serving skew | Compare a matched set of requests with the appropriate offline reference, as published at request time. Check definitions, key encoding, join coverage, defaults, transformation order, null state, units, dtypes, request overrides and latency. |
| FS10 | Data contract or rollout regression | Trace renamed and removed columns to training, batch, existing model versions and online lookups. Confirm a compatible feature and model rollback pair. Check drift and error on slices with sufficient support. |

### Explicit point-in-time example

At 10:00 UTC, the same entity has a value 7 effective at 09:00 and readable at 09:03, plus a value 9 effective at 09:55 and readable at 10:07. Under an inclusive, latest-effective-then-latest-available contract, 7 is correct. Selecting 9 leaks information. At 10:08, 9 is eligible. An update that arrived tomorrow cannot rewrite the original decision. If the task concerns a known future schedule, use the contract's known-in-advance semantics instead of blindly rejecting future effective dates.

For the common past-event case require entity match, event time at or before prediction, version available at or before prediction, then the configured age window. Order the eligible set only. Never select the newest record and discard it afterwards, since that may lose an older valid state. For features computed over events, first reconstruct the eligible event versions, resolve corrections and deletions, then aggregate the window. A latest-value lookup is not a rolling sum.

### Databricks checks

- Identify Unity Catalog Feature Engineering, legacy Workspace Feature Store, Feature Views or a custom SQL pipeline. Verify time-series designation, entity keys, lookup key and `timestamp_lookup_key`, not just the presence of a date column. Verify the score input timestamp type. An AS OF lookup using the declared timestamp does not recover unrecorded availability history.
- For the documented time-series `FeatureLookup` path, lookups do not skip a stored null. Check `lookback_window` during training and batch. Online lookup can return the latest published value irrespective of that lookback. Verify provider, publication mode, retention, sync lag and any consumer-side freshness policy separately.
- Never compare a historical offline row with a live, newer online value without aligning versions. If only current online state exists, use permitted logged feature vectors or a controlled replay. Otherwise mark historical parity BLOCKED. Do not override features in a request intended to test lookup. An override can hide a broken lookup.
- For a view or on-demand computation, preserve the request inputs and serving clock needed for replay. For a batch-only product, exclude online with a documented reason. Do not provision an endpoint for QA.
- Reconcile outputs for each affected domain with the same logical cut. For a narrow feature check the eligible population only. For a shared date rule require evidence for every affected final output. Never repoint production to disposable QA tables.

Use [the synthetic offline example](offline.md) for a narrow temporal reference. Confirm actual storage and runtime semantics separately.
