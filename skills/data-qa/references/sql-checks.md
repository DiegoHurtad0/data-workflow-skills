# Read-only diagnostic queries

These SELECT templates use logical fixture relations. Adapt names, data types, entity keys, version filters and cutoff semantics in an authorized workspace. Keep the source and target bounded to the same population and snapshot. Review cost and permissions before execution. An empty scope is not an automatic pass. The portable examples use standard SQL exercised with local SQLite fixtures. They require verification on the target Spark runtime.

## Check population, multiplicity and amount separately

Assume expected_rows is derived independently at one row per non-null entity and actual_rows is the candidate at that grain. Require non-null numeric amounts in this fixture. Use exact arithmetic for integral amounts. Test other null policies or tolerances explicitly. Include all key components in production.

```sql
WITH tagged AS (
  SELECT entity_id, amount, 1 AS want, 0 AS got FROM expected_rows
  UNION ALL
  SELECT entity_id, amount, 0 AS want, 1 AS got FROM actual_rows
), per_key AS (
  SELECT entity_id, SUM(want) AS n_expected, SUM(got) AS n_actual,
         SUM(CASE WHEN want = 1 THEN amount END) AS expected_total,
         SUM(CASE WHEN got = 1 THEN amount END) AS actual_total
  FROM tagged GROUP BY entity_id
)
SELECT COUNT(*) AS keys_seen,
       COUNT(CASE WHEN entity_id IS NULL THEN 1 END) AS null_key_groups,
       COUNT(CASE WHEN n_expected > 1 THEN 1 END) AS ambiguous_expected,
       COUNT(CASE WHEN n_expected > 0 AND n_actual = 0 THEN 1 END) AS missing_keys,
       COUNT(CASE WHEN n_expected = 0 AND n_actual > 0 THEN 1 END) AS extra_keys,
       COUNT(CASE WHEN n_actual > 1 THEN 1 END) AS multiplied_keys,
       COUNT(CASE WHEN n_expected = 1 AND n_actual = 1
                  AND (expected_total IS NULL OR actual_total IS NULL
                       OR expected_total <> actual_total) THEN 1 END) AS amount_issues
FROM per_key
```

An invalid expected key makes the oracle inconclusive. A null key group count counts groups, not rows. Inspect membership before explaining totals.

## Find contaminated historical selections

Each row in selected_features contains a unique prediction_id and a stable matched_id. An unmatched prediction is represented by a null matched_id. Use UTC timestamps in the same precision. This past-event, inclusive example detects future and late records. It cannot prove the latest eligible version was chosen. Compare with an independent lookup, and reconcile prediction IDs separately.

```sql
SELECT COUNT(*) AS selections,
       COUNT(DISTINCT prediction_id) AS prediction_ids,
       COUNT(CASE WHEN matched_id IS NULL THEN 1 END) AS unmatched,
       COUNT(CASE WHEN prediction_at IS NULL OR
            (matched_id IS NOT NULL AND (effective_at IS NULL OR available_at IS NULL))
            THEN 1 END) AS unknown_clock,
       COUNT(CASE WHEN matched_id IS NOT NULL AND effective_at > prediction_at
            THEN 1 END) AS future_events,
       COUNT(CASE WHEN matched_id IS NOT NULL AND available_at > prediction_at
            THEN 1 END) AS late_versions
FROM selected_features
```

## Check replay equivalence as a multiset

For this example all business columns are entity_id and amount. Exclude volatile operational metadata deliberately. Include every contract-relevant column in real comparisons. Unknown input coverage remains a blocker even when both outputs are empty.

```sql
WITH variants AS (
  SELECT entity_id, amount, 1 AS delta FROM initial_run
  UNION ALL
  SELECT entity_id, amount, -1 AS delta FROM replay_run
), changes AS (
  SELECT entity_id, amount, SUM(delta) AS balance
  FROM variants GROUP BY entity_id, amount
)
SELECT COUNT(*) AS changed_groups,
       COALESCE(SUM(ABS(balance)), 0) AS row_multiplicity_delta
FROM changes WHERE balance <> 0
```

Row equality does not establish exactly-once effects on other systems. Verify the relevant operation or sink independently.
