# Data science ticket guidance

## Classify the deliverable

Choose the smallest useful unit of value. Apply only the checks relevant to that unit; do not turn every analysis into a production engineering project.

| Work type | Contract around | A valid deliverable |
|---|---|---|
| Discovery or research | A decision, question, hypothesis, and stopping rule | Reproducible findings and a supported recommendation, including a negative or inconclusive result |
| Business analysis | A defined population, metric, period, and decision | Reconciled calculations, interpretation, limitations, and next action |
| Experiment design | Assignment unit, treatment, outcome, and decision rule | An executable protocol with measurement and validity checks |
| Model evaluation | Baseline, prediction moment, evaluation population, and intended use | Reproducible comparison, uncertainty, error analysis, and recommendation |
| Data or instrumentation | Grain, schema, freshness, reconciliation, and consumer need | A verified data product or a documented feasibility finding |
| Production change | Expected behavior and operational requirements | An integrated change with the verification and operating guidance its contract requires |

## Refine the contract

1. Identify the business decision before choosing a technique. Separate business success, model performance, and operational acceptability.
2. Record the currently agreed scope with its source and version. Treat an explicit user instruction as a source; do not invent a separate approver or missing approval requirement.
3. Keep suggested scope changes and thresholds visibly proposed until agreed. Preserve prior decisions and explain the effect of a scope change on deliverables and acceptance.
4. Give each acceptance criterion a stable ID, observable condition, verification method, and evidence reference. A task checklist tracks actions; it does not prove acceptance.
5. Reference the applicable quality policy or Definition of Done. Use a lightweight readiness check to expose ambiguity; continue useful authorized work when missing details are nonblocking.
6. Define a concrete next action, its owner, and its expected result. For exploration, propose a review point or stopping rule without promising that a useful predictor will exist.

## Choose relevant verification

Select checks based on the decision and failure modes. Mark a missing requirement as unknown or proposed; do not silently make the following table mandatory.

| Context | Check or specify |
|---|---|
| Metrics | Formula, numerator/denominator, units, currency, timezone, aggregation, exclusions, and zero/missing handling |
| Data | Source, grain, keys, joins, duplicates, coverage, freshness, and reconciliation appropriate to the claim |
| Reproducibility | Query/code revision, parameters, data version or extract cutoff, environment/run reference, and saved results |
| Prediction | Prediction moment, feature availability at that moment, target horizon, leakage, and production availability |
| Evaluation | Baseline, independent evaluation, temporal/entity splits when needed, uncertainty, and relevant error costs |
| Experiments | Assignment and analysis units, comparability, exposure, interference, measurement window, and decision rule |
| Delayed outcomes | Event date, extraction/as-of date, maturation policy, revisions, and missing outcome handling |
| Attribution | Mapping cardinality, shared identifiers, attribution window, and the level at which a conclusion is defensible |
| Production | Only the applicable integration, monitoring, latency/cost, recovery, and ownership requirements |

Do not infer causality from an observational comparison. Do not present a small pilot or a few sprints as proof of statistical reliability. Describe limited samples; configure thresholds to the decision and evidence available.

## Keep assessments separate

Maintain four dimensions independently and attach the supporting source:

| Dimension | Example values or distinctions |
|---|---|
| Work state | In progress, in review, completed; distinguish local assessment from official tracker state |
| Evidence level | Proposed, synthetic, real-data descriptive, independently evaluated, production observed |
| Outcome | Favorable, unfavorable, inconclusive, not evaluated |
| Acceptance | Not required, pending under an agreed policy, accepted, rejected, requirement unknown |

Use `scripts/ticket_store.py` for the ticket's JSON state and readiness checks as directed by the core skill. Keep the human contract linked to that state; do not create a competing metadata record.

Treat evidence levels as descriptions, not an automatic promotion ladder. Passing synthetic tests supports implementation behavior under those cases; it does not establish real-world predictive quality or business impact.

For each material claim, retain the evidence reference, code/query or artifact version, data as-of date, and applicable population. Distinguish source event time from observation time. Preserve superseded findings instead of silently replacing their history.

If a late payout or label revision changes a result, explain the changed observation and its scope. Do not attribute the change to a model improvement without evidence. Record user-reported findings as such until independently checked; do not discard them solely because they arrived in chat.

## Review and close

1. Evaluate each criterion against its evidence and the agreed contract version. Report satisfied, unsatisfied, or not yet verifiable conditions rather than a fabricated completion percentage.
2. Close a research deliverable with an unfavorable or inconclusive outcome when the agreed work, evidence, limitations, and decision support have been delivered. If a promised criterion remains unmet, propose a scope decision; do not quietly redefine success.
3. Distinguish research completion from permission to deploy. Evaluate implementation and production work against their own contracts.
4. Require stakeholder acceptance only when the actual workflow or agreement requires it. Preserve pending acceptance separately from technical completion; do not invent a review gate or reviewer.
5. Suggest the appropriate tracker transition with its reason. A completed checklist or local assessment alone must not silently change the official status.
6. Capture the next decision and reusable learning. Link follow-up work without expanding the finished ticket indefinitely.

## Reuse existing knowledge

Link the existing data dictionary, metric definitions, experiment tracker, dataset catalog, and related-ticket evidence. Update the canonical shared reference when authorized; avoid conflicting copies inside every ticket.

Use existing run systems such as MLflow when present. Record run/artifact links in the ticket instead of rebuilding an experiment database in Markdown.

## Primary references

- [Google: experiments](https://developers.google.com/machine-learning/managing-ml-projects/experiments): baselines, reproducibility, negative results, and stopping decisions.
- [Google: measuring success](https://developers.google.com/machine-learning/managing-ml-projects/success): business, model, and acceptability metrics.
- [scikit-learn: data leakage](https://scikit-learn.org/stable/common_pitfalls.html#data-leakage): information unavailable at prediction time.
- [Scrum Guide](https://scrumguides.org/scrum-guide.html): shared quality commitments and adaptive planning.
- [MLflow Tracking](https://mlflow.org/docs/latest/ml/tracking/): parameters, code versions, metrics, datasets, and artifacts.
