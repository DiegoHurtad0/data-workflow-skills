# Evidence policy

## Scope and provenance

Freeze criterion, domain, stage, scope revision, code identity, data or fixture version, applicable checks, minimum evidence type, environment and risk before execution. A synthetic test proves a fixture claim only. A material change to scope or version requires a new review and re-evaluation of affected checks. Record prior evidence as historical. Reconcile inconsistent reruns before claiming a fix.

One row per check with its own ID. For example AC2/domain-a/final and AC2/domain-b/final cannot be discharged by the same successful isolated check. Reuse a single run only when it covers both and each result is separately verifiable. NA requires a documented reason and an agreed exclusion outside the required set. Keep a previously required test missing or blocked until the contract is explicitly revised.

## Severity and confidence

| Impact | Example | Response |
|---|---|---|
| P0 | Irrecoverable corruption or severe unauthorized exposure | Stop affected action and escalate through the allowed process |
| P1 | Material wrong decision, broken primary metric, leakage, silent loss of a required population | Fail the affected decision when verified |
| P2 | Bounded correctness or reliability issue with a viable workaround | Fix or record explicit acceptance, owner and condition |
| P3 | Minor issue with low impact | Document separately, avoid inflating recommendations into defects |

High confidence follows a direct reproduction or decisive artifact. Medium has a material assumption. Low is a hypothesis. Record the evidence and the impact independently. A suspected high-impact issue can block a decision without becoming a confirmed defect. A verified mandatory failure always fails regardless of severity. Separate pre-existing defect, new regression, flaky result, infrastructure failure and open question. Preserve intermittent failures even on a later successful attempt.

## Decision order

1. Confirmed high-impact issue or verified mandatory failure on this scope → FAIL. Keep missing checks visible even when failing.
2. Missing, stale, conflicting or unverified mandatory evidence, unresolved serious risk, or unknown agreement → BLOCKED. A check that could not run is NOT_RUN or BLOCKED, not a failed assertion.
3. Otherwise, only accepted lower-impact remaining risks with a documented condition and owner → PASS_WITH_CONDITIONS. An unaccepted open risk keeps the decision blocked.
4. Otherwise all agreed required checks pass → PASS_SCOPED. Report coverage as a numerator and denominator with named missing checks. Never average away a blocker.

When a scientific quality criterion and a performance target differ, issue separate decisions. A sound evaluation may confirm a model performs worse. Do not call an experiment a failure simply for finding no effect. The local decision helper checks a strict subset of these rules over explicit records. It never authenticates artifacts or grants release approval.
