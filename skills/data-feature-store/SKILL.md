---
name: data-feature-store
description: "Design, reuse, implement, backfill, publish, migrate or retire a feature, feature table, Feature View, time series lookup, training set or serving pipeline in Databricks or SQL. Use for feature engineering, tienda de variables, variables históricas, features compartidas, point-in-time, materialización and training-serving skew fixes. Route independent verification to data-qa. Diseñar una variable histórica, gestionar cambios de reserva y cancelación tardía, preparar datos de entrenamiento."
metadata:
  version: "1.0.0"
---

# Feature Store development

Load [data-rules](../data-rules/SKILL.md) first. Work in the authorized target. A link or exploratory question starts in read-only mode. Respect current authorization. Use Spanish by default. Give the user one concrete decision, the evidence and the next action.

## 1. Find the existing definition

- Resolve the ticket, consumer, decision time, entity and visible version. Locate the registry or project dictionary, actual producer, job configuration, feature lookup, training set, batch scoring and any serving consumer. Use `data-layout` when missing a map and `data-impact` to trace shared paths. Prefer metadata and source code before any data scan. Do not infer permission for a query or job.
- Search for semantic aliases and duplicates by source, population, unit, key order, time grain, window boundaries, availability, transformation and null policy. A name match alone proves little. Return the closest definition, path, version and one material difference. Do not assert absence beyond the inspected scope.
- **Reuse** an equivalent governed feature. **Extend** only with compatible semantics and confirmed reader tolerance. **Version** a changed definition, key, window, clock, default or type. **Create** when the gap is evidenced. **Investigate** when a missing decision could change the design. Keep unrelated work moving.
- Preserve the project's structure and ownership. Keep reusable transformations near tested application code, orchestration in the existing pipeline layer, configuration in its established home, synthetic cases in tests, and contract metadata in the registry. A notebook should call shared logic once. Name concrete paths. Do not restructure the repository on a feature ticket.

## 2. Freeze one contract

Use the existing record or the [shared contract](../data-qa/assets/feature-contract.md) with the [implementation fields](assets/plan.md). Fix population, output grain, source snapshot, event time, first available version, computation time, effective window, publication delay and decision clock. Record a separate label maturity rule for training. Choose the entity-only snapshot, historical lookup, rolling event aggregation or request-time computation that matches the business question. Document timezone, precision and correction semantics.

Write one hand-calculated example and a counterexample before coding. Distinguish absent history, missing value, stored zero, deleted event and expired value. Never invent SLA, tolerance, imputation, or the history needed to reconstruct an old decision.

## 3. Implement within scope

1. Follow the [Databricks decision guide](references/databricks.md). Reuse the established stack and test conventions. Keep source versions, key types, units and temporal logic identical across training and serving unless an intentional difference is documented.
2. For versioned windows, use [the reconstruction procedure](references/replay.md). Resolve the version known at each cutoff before filtering event time. A latest-value lookup solves a different problem. For an actual as-served reconstruction, read logged published values or reconstruct the publication clock.
3. Scope the smallest affected domains, partitions, entities and cutoffs. Declare expected cost and a stop condition before running anything substantial. Keep the prior path intact. Run writes or jobs only to an authorized target. Avoid table-wide overwrite, unbounded replay, production endpoint changes and raw data exports.
4. Stage a candidate at a fixed source snapshot. Recompute affected keys deterministically. Reconcile inserts, updates and removals against the full calculation for the same bounded scope. Replay a fixed batch twice. Confirm the second run leaves identical rows, including values and null state. Treat missing prior versions as a reconstruction gap.
5. Run selected producer tests. Then pass source references, candidate version, expected values, known gaps and rollback to [data-qa](../data-qa/SKILL.md) for the applicable FS01–FS10 checks. Keep the independent expected result separate from the implementation. Use `data-forecast` for temporal evaluation. Never turn a successful job into approval.

## 4. Roll out, observe or retire

Check actual readers before promotion, including pinned model versions. For breaking changes, supply a parallel version, overlap window, comparison and ordered consumer migration. Preserve a working feature, lookup configuration, publication state and model pair for rollback. Set the owner and trigger for fallback. Retire only after verified absence of readers, observed retention window and authorized cleanup. Never infer production authorization from a passing test.

Track population coverage, duplicate keys, late and rejected events, staleness by consumer and shard, null/default rates, drift on comparable slices, materialization cost and online latency where relevant. Link each alert to an owner and action. Evaluate model impact separately when labels mature.

## Return a compact result

Report decision and evidence path, affected readers, exact proposed or implemented change, one cutoff with expected and observed values, tests and gaps, rollback and next owner. Mark work as designed, implemented, materialized, verified or published only to the level demonstrated. Update the authorized registry once via `data-memory` and hand off its reference. Keep all project records outside this kit.
