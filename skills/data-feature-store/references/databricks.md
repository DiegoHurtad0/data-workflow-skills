# Databricks implementation decisions

Capture cloud, workspace capabilities, runtime, SDK versions, source pipeline and current reader contract first. These references describe supported Databricks paths. Confirm availability in the actual deployment. Use the provider documentation for its cloud.

| Evidence in the project | Decision and verification |
|---|---|
| SQL, Delta or a notebook-owned snapshot | Preserve the established path. Trace the unique grain, refresh and history. A latest-only snapshot cannot demonstrate an earlier value. Avoid introducing a second registry to solve a narrow ticket. |
| Unity Catalog feature table | Inspect the three-part identity, Delta schema, primary key, team ownership, lineage and actual duplicates. A declared primary key needs a uniqueness check. Update the owning pipeline definition where it manages table schema. |
| Historical feature table | Verify the declared time-series key, e.g. `TIMESERIES` or supported `timeseries_columns`, in addition to the entity keys. Inspect `FeatureLookup`, ordered `lookup_key` and `timestamp_lookup_key` on prediction rows. An ordinary timestamp key can yield exact equality. Prove what a row's timestamp represents. |
| Feature Views | Where supported, evaluate a shared declarative definition for reusable aggregations. Check source clock, filter, aggregation, window, training computation, materialization cadence, output mode and compatible readers. Verify actual late-arrival behavior before adopting. |
| Workspace Feature Store | Identify legacy APIs including `timestamp_keys`. Keep current semantics. Plan any migration separately after mapping readers, retention and runtime support. |
| Online dependency | Check published version, latest versus historical semantics, refresh lag, retention, endpoint signature, freshness policy and request overrides. Reconstruct the exact request. Keep the batch-only case explicit when there is no endpoint. |

## Work through one reader

1. Freeze the approved snapshot and resolve key dtype, ordering, null policy and cardinality. Compare expected population against actual rows by shard before joining. Match keys without silently changing leading zeros, time zones or tenant scope.
2. Trace one training record through the current client's `create_training_set` or existing SQL. For stored feature lookups, inspect requested column names, aliases, exclusions, label and row-level timestamp. Exclude label-derived data. Fit transformations only on the training split and package transformations needed at scoring time.
3. Where automatic retrieval is required, verify logging through the supported feature engineering client with the training set and the actual model signature. Identify any extra edits to the loaded frame that would disappear at inference. Verify scoring with a held-out input without prefilled feature columns. Test deliberate overrides separately.
4. For the documented table path, distinguish historical lookback from latest published state. A stored null can be the selected value. Check requested cutoff, retrieved version and published watermark at scoring. Use the client's batch path or the real consumer adapter when authorized. A historical replay cannot prove current endpoint behavior.
5. Before any cutover compare bounded samples and aggregate coverage against the existing path, including forgotten readers. Hold if publication is partial, incompatible or stale for the agreed consumer. Restore the known-good reader and its compatible feature version before removing a candidate.

## Sources

- [Unity Catalog feature tables](https://docs.databricks.com/aws/en/machine-learning/feature-store/uc/feature-tables-uc) and [constraints](https://docs.databricks.com/aws/en/tables/constraints)
- [Historical joins and lookup behavior](https://docs.databricks.com/aws/en/machine-learning/feature-store/time-series) and [Feature Views](https://docs.databricks.com/aws/en/machine-learning/feature-store/feature-views)
- [Training and model logging](https://docs.databricks.com/aws/en/machine-learning/feature-store/train-models-with-feature-store) and [automatic feature retrieval](https://docs.databricks.com/aws/en/machine-learning/feature-store/automatic-feature-lookup)
