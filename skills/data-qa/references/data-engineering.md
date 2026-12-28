# Data engineering review

## Locate the real computation

Identify the current branch, revision, runtime, notebook state, job entry point, parameter sources, table versions, SQL session timezone, output permissions, tests and consumer. Establish whether the visible notebook, packaged library and scheduled job use the same logic. Inspect generated SQL, branch conditions, configuration overrides and notebook includes when relevant. Record unavailable dependencies.

Never infer data quality from a green workflow. Use the existing framework. Prefer synthetic unit cases and bounded read-only checks on approved data. Confirm scan and runtime constraints. A LIMIT can still read large inputs. Test environments and side effects need separate verification. A notebook may contain writes or job invocations earlier in the execution chain.

## Choose the smallest sufficient level

| Level | What it can establish | What remains open |
|---|---|---|
| Static | Incompatible contracts or a demonstrable code defect | Behavior on runtime data |
| Unit fixture | Given inputs produce the agreed rows for a transformation | Real population and final joins |
| Isolated QA | An affected component works on that cohort and snapshot | Downstream fanout, defaults or consumers |
| Integrated | Consumer result at the tested version, scope and cutoff | Other environments, unseen periods or serving paths |
| Operational | Rollback, monitoring and behavior under controlled conditions | Authorization to change production |

A tiny unit case usually comes first. Escalate when a shared helper, temporal filter, window, entity key, eligibility rule or final population changes. For a narrow event aggregate, entities with no matching event may be absent by design. The consolidated output can still require those entities with a default. Agree on both expected populations before comparing counts.

## Controls to select

- **Schema and keys** · Check key grain including composite or slowly changing dimensions, nulls, blank strings, NaN, infinity, enum drift, type widening, decimals, units and key encoding. Verify missing partitions and unexpected historical rewrites against a trusted manifest.
- **Joins** · Profile multiplicity on both sides per key. Audit inner join losses and fanout separately. Reconcile anti-joins in both directions, measures before and after, defaults and per-key values. Equal total row counts can conceal simultaneous losses and duplications. Prevent accidental null-to-null matches unless required. Test overlapping effective intervals.
- **Business time** · Confirm event versus processing time, time zone, day boundaries, inclusive edges, leap days, daylight transitions and timestamp precision. Check tie order in window functions. Verify independent source and target cutoffs. Use a half-open window only where the contract specifies it.
- **Incremental and streaming** · Compare equivalent full and incremental builds over a bounded partition. Test identical replay, late arrivals on either side of a watermark, duplicate source rows, checkpoint restart, correction and deletion. Confirm data and side effects. Never reset a live checkpoint. A stale cached output is a blocker when provenance is missing.
- **Notebook and Spark** · Inspect hidden state, non-deterministic ordering, unseeded samples, cache reuse, environment-dependent paths and broad collects. Where authorized, run in a clean context, compare output multisets after canonicalization, preserve multiplicity and separately assert ordered behavior when required. Compare floating values under a justified tolerance, never rounded display alone.
- **DQX, dbt and Lakeflow** · Reuse declared tests and contracts. Distinguish row rules from cross-row or whole-dataset checks. A warning can permit invalid rows. Dropping or quarantining rows can bias the resulting population. Reconcile source, valid, rejected and replayed counts by cohort. A failing flow may lack a metric, which is unknown rather than zero. dbt unit fixtures verify logic. Materialized data still needs population tests.

## Independent reproduction

A customer has two events. Another has one. A dimension with two versions for the first customer and none for the second can produce plausible totals while changing membership. Use a tiny independently specified key set. Verify per-key matches and the business aggregate. Never repair an unexplained fanout with DISTINCT.

For tests that depend on edited logic, run the original and candidate on the same fixture and source vintage. Record omissions and prior failures. When an existing QA notebook calls the same function as production, add one independently calculated expected row. Use [SQL probes](sql-checks.md) where appropriate.
