# Reconstruct a rolling feature

## A small reference with fixed semantics

Run `python3 scripts/window.py --demo` from this skill folder. Python 3.10+, local standard library, no writes. For another small synthetic example use `--fixture FILE`. See [window.py](../scripts/window.py) for the example. It computes integer sums and event counts, without contacting a workspace. Use it for design and boundary cases. Production processing and independent QA require their own implementation.

- `hours` is an elapsed positive integer window. `cuts` contains unique prediction `id`, `entity` and offset-aware `at` timestamps. `events` contains stable `entity` and `event` strings, `effective` event time, `usable` availability of the specific event revision and integer `units`. Only this example uses a null payload as an explicit retraction. Model missing measurements separately.
- For each prediction consider only versions usable by that instant. For each entity and event choose its latest available revision. Reject different payloads at the same availability instant. Collapse exact replays. Then remove retracted events and select effective times in `[at − hours, at)`. Keep predictions with no matches. Output zero count and null sum for no history.
- This assumes the source version can be computed on demand at the cutoff. If a job runs hourly or a replica lags, use the last successfully visible materialization and its own inputs. Record both feature cutoff and reader availability.

| Prediction UTC | What was known | Count | Sum |
|---|---|---|---|
| 10:00 | Event A at 09:00 was 7. B at 10:00 is on the excluded upper edge. | 1 | 7 |
| 11:00 | A was corrected to 9 at 11:00. B contributed 0. | 2 | 9 |
| 12:00 | A left the window. B was retracted at 12:00. | 0 | null |

## Bound the recomputation

For the convention above an event at `e` contributes to cuts `e < t ≤ e + W`. For an update available at `a`, take the union of the old and new event ranges, intersect with `t ≥ a` and the affected prediction population. Where a newer version supersedes the update, stop its influence at the next usable version. If a correction changes entity, invalidate both entity ranges using a stable cross-version identifier or an explicit old-key retraction. The example assumes stable ownership. For partitioned data include preceding input history so the first output window is complete.

A correction moving an event from 09:00 to 07:00, first available at 10:30, with W = 2 h, removes the 11:00 contribution. It cannot change the 10:00 as-known result. Filtering to the new event time alone misses a required removal. Preserve restated business history as a separate version when requested.

## Safe execution order

1. Freeze availability history, version identifiers, cutoff list, affected entities, expected output key and watermark. If a latest-only source lost earlier revisions, report the missing evidence. Do not invent earlier states.
2. Bound the scan, read both before and after changes, and preserve tombstones. Resolve ties by contract. If operating in Spark, avoid an unconstrained prediction-by-event cross join. Bound keys and dates and check the physical plan.
3. Write only an authorized isolated candidate. Validate source uniqueness before merge. Handle keys no longer producing a row within the exact affected scope. Never delete unmatched rows outside it. Compare full and incremental output on the same snapshot by key, value, presence and cutoff.
4. Retry the same input and verify identical state, including removed keys. Advance the checkpoint after successful reconciliation. Record partial failures and the last complete version per downstream reader. Test interrupted replay and recovery separately.
