# Feature implementation record

Append to the approved [feature contract](../../data-qa/assets/feature-contract.md) or link existing fields. Keep one record per version in the project's governed store. Use unknown for missing evidence.

| Decision | Evidence or value |
|---|---|
| Existing definition and nearest alternative | Path, owner, version, semantic difference |
| Reuse, extend, version, create or investigate | Rationale and compatibility boundary |
| Physical producer and reader map | Code, job, feature, training set, model, batch or online |
| Storage and clock | Table or view, available version, publication delay, timezone and precision |
| Candidate change | Minimal files, isolated target, changed keys, partitions and budget |
| Incremental replay | Old and new affected ranges, checkpoint, deduplication, deletions, retry |
| Example before implementation | Synthetic inputs, expected outputs, cutoff, negative control |
| Acceptance evidence | FS IDs, independent comparator, scope, actual result, gaps |
| Rollout | Reader order, observation period, owner, thresholds and source |
| Recovery | Known-good feature, publication and model versions, restore order, recovery test |
| Retirement | Last known reader, evidence, retention boundary, authorized owner |

### Example of a decision

An existing 7-day count uses the last seven UTC calendar dates. A new consumer needs exactly 168 elapsed hours at each prediction. At noon the lower boundary differs. Reuse event lineage and deduplication. Version the aggregation and preserve the prior reader. Check both results around midnight and at the 168-hour boundary. A rename alone would expose existing consumers to a changed definition.
