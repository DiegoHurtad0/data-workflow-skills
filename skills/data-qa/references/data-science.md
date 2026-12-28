# Data Science QA

Start with the decision, estimand or prediction objective. Record the baseline, business cost of error, populations, metric definition, operating point, intended use, data vintage and agreed decision rule. Evaluate a method separately from whether it produced a favorable outcome. A sound negative experiment can pass QA.

## Analysis, SQL metrics and experiments

1. Recompute one decision-critical metric from source components. Verify denominator eligibility, currency, units, time windows, time zone, zero and missing handling. Use ratio of sums versus average of ratios as defined. Check an incomplete period, changing mix and at least one key subgroup. Validate confidence and narrative against underlying counts.
2. Verify unit of assignment, exposure, analysis and clustering. Inspect point of randomization, expected allocations, sample ratio mismatch, post-treatment filtering, differential attrition, cross-arm contamination and interference. A mismatch is a symptom to investigate. Avoid causal sign-off while material integrity issues remain unresolved.
3. Identify intended effects, guardrails, MDE or precision goals, test family, power assumptions and stopping rule. Repeated looks require a suitable analysis. Preserve primary versus exploratory comparisons. Validate independence assumptions, uncertainty at the correct unit, multiple testing and practical significance. Report effect and interval even when a threshold is not crossed.
4. For observational studies test the identification assumptions, cohort selection, confounding, overlap and sensitivity. Use associative wording when causal support is absent. For attribution check deduplication, competing windows, late credit, currency and matched versus unmatched totals.

## ML and forecasting

| Stage | Challenge | Minimal evidence |
|---|---|---|
| Input | Identify target proxies, late labels and data available only after the outcome | Per-feature availability trace and mature label rule |
| Split | Match deployment. Review dates, entity leakage, overlapping windows and repeated records | Fold manifest with training freeze, validation start and per-fold sample counts |
| Fit | Fit imputation, encoders, scaling, feature selection, resampling and calibration on the intended training partitions only | Fitted pipeline provenance for each fold and untouched final evaluation |
| Comparator | Use the incumbent or agreed baseline on identical examples, labels, weights, horizon and window | Aligned paired predictions and rejected or missing cases |
| Metrics | Independently calculate the agreed metric and business loss with explicit units | Numerator, denominator, sample size, held-out results, uncertainty and relevant slices |
| Robustness | Check rare groups, missing features, new entities, seasonality, drift and out-of-range inputs | Segment support, representative failure, stress response and documented fallback |
| Operations | Verify model signature, feature pipeline version, deterministic seeds where meaningful and dependency versions | Reproducible run reference, latency and cost where relevant, rollback and monitoring owner |

For a random split, prove it fits intended deployment. For time-dependent decisions enforce training information available by each fold's fit time, including delayed outcomes. A chronological split alone is insufficient when labels mature later. Use group isolation when evaluating unseen entities. Returning entities can legitimately cross folds in a future-period problem. Check selection bias from excluding cold starts.

### Choose the metric by task

- **Classification** · Inspect class prevalence, PR or ROC curves as appropriate, confusion matrix at the operating threshold, calibration and cost of false positives versus missed cases. Do not optimize a threshold on the final holdout.
- **Regression** · Reconcile residual sign, raw versus transformed units, tails, heteroskedasticity and uncertainty. Compare against a simple baseline. For zero denominators use the agreed rule and show excluded counts.
- **Forecasting** · Use `data-forecast` when available. Specify issue time, target interval, horizon, frequency, cutoff, embargo where justified, data vintage and retrain cadence. Compare rolling origins against a last-observation or seasonal-naive benchmark under the same information set. Report errors and signed bias by horizon and segment, interval coverage and width when forecasting intervals. Reconcile aggregate and bottom-up units. For dependent windows avoid treating every forecast as independent.
- **Ranking or recommendation** · Confirm candidate generation, exposure and position bias, negative sampling, cutoff k, session grouping, cold-start coverage and ties. Separate gains in offline ranking from online business effect.
- **Optimization** · Recompute feasibility, units and objective independently. Check every hard constraint, boundary values, integrality tolerance, solver status, optimality gap, infeasible cases and sensitivity. Validate a tiny instance by enumeration where feasible.
- **Generative systems, if in scope** · Evaluate retrieval recall, citation entailment, unsupported claims, abstention, tool outcomes, permissions, cost and latency separately. Use held-out cases, negative controls and independent adjudication. Verify externally visible state before crediting any action.

## Release and monitoring

Separate distribution drift, training-serving skew, label drift and measured degradation. Compare like-for-like time windows, stable bins, support and seasonality. Test a broken feature, missing partition and delayed label. Set thresholds only from an approved requirement or validated baseline. Document the action for each alert. Establish whether the deployed model and its feature definitions can be restored together. Report unmet operational checks individually. Never promote a model from a report.
