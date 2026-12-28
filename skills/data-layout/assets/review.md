# Structure review · <project> · <observation ID>

Scope and limits · <authorized component, readable areas, omitted or unresolved paths>
Versions · <before and after commits or workspace revision, dirty changes, observed time with zone>
Type and domain · <deliverable, subsystem, consumer>
Trace · <entry path> → <transform> → <output contract> → <test or evidence>

| Dimension | Before and source | After and source | Verdict or remaining uncertainty |
|---|---|---|---|
| Entry point and owner discoverable | | | |
| Imports, notebook links and deployment references intact | | | |
| Shared logic has one verified implementation or an explained exception | | | |
| Test coverage of affected behavior and reproducibility | | | |
| Temporary QA artifacts separated from deliverable code | | | |
| Documented grain, time cutoff and output owner where relevant | | | |
| New agent can recover next action and exact revision | | | |

| Priority | Evidence and risk | Current path | Proposed change or path | Consumers | Test | Rollback |
|---|---|---|---|---|---|---|
| | | | | | | |

Use verified, gap, unknown, or not applicable. A skipped test is unknown. Do not average confidence or give a percentage without a valid denominator. Record a failure that was reproduced separately from a risk inferred by inspection.

One next action · <actor, task and check>
Storage · <existing record and verified revision, or proposed delta only>
