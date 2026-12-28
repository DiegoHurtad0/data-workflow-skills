---
name: data-layout
description: "Review the structure of an existing data, SQL, notebook, pipeline or ML project. Map files and dependencies, surface maintainability issues, design a reversible improvement and compare before versus after. Inventario de archivos y carpetas, estructura del repositorio y mapa de dependencias."
---

# Inspect first and follow the evidence

Apply [data-rules](../data-rules/SKILL.md) first. Identify existing registries and entry instructions before proposing any new policy or feature location.

## Establish the current structure

1. Confirm the authorized work root independently of the playbook. Read the nearest relevant project rules, README, ownership or portfolio index, build and test configuration. Check active branch and local changes when available. Record the inspected revision. If only a notebook or partial directory is visible, delimit coverage.
2. Inspect the first two levels before going deeper into the affected subtree. Separate tracked source, runtime configuration, generated outputs, QA scratch, docs, tests and private operational records. Do not open secrets, customer exports, raw datasets, unrelated folders, hidden credentials, or notebook results. Avoid following symlinks. Never upload the inventory.
3. If local tools are permitted, [inventory.py](scripts/inventory.py) is an optional bounded filename-only helper. Run `python3 <skill-directory>/scripts/inventory.py <target>` after reviewing it. Otherwise use the visible workspace tree. Names are sensitive metadata too. Exclude personal-data directories and examine project-specific restricted paths before using a generic inventory. An allowlisted subtree is preferable when paths use unfamiliar conventions. Paths alone give leads. Do not treat similar names as proof of redundancy.
4. Trace a real path from a job, query, bundle resource or notebook through its callers, helper or SQL definitions, source contract, outputs and tests. Verify relative imports, notebook links, dashboard references, parameters, deployment paths, external schedulers and dynamic dispatch where visible. Mark uninspected dependencies unknown. Use `data-impact` if a ticket is present.
5. Classify the work by deliverable and by affected domain independently. Recognize feature engineering, data quality, pipeline, analysis, forecasting or reporting. For a mixed repo map modules, avoid assigning one type to everything.

## Propose a better organization

- Preserve established conventions if they work. Compare at least one lower-cost option such as adding an index or a test beside existing code. Recommend a move only for a demonstrated problem. A clean project can have zero proposed moves.
- Investigate competing implementations, reusable logic trapped in notebooks, fragile paths, unnamed outputs, stale docs, missing reproducible checks and mixed QA/production destinations. State the observed failure mode. Avoid classifying files as obsolete from age alone.
- Prioritize by potential data error or broken deployment first, then repeatable cost, then clarity. For each recommendation record current path, evidence, proposed destination or in-place edit, callers to update, owner, risk, check and rollback. Limit the first batch to three findings.
- Under an explicit implementation task, change one coherent unit in the agreed branch. Preserve unrelated edits. Inspect affected callers before moving anything. Compare tests or dry runs, path resolution, schema, grain and output equivalence where applicable. Never delete possible duplicates or rewrite a production job from an audit request.

## Evaluate the change

Use [the review card](assets/review.md) or the project equivalent. For each dimension report verified, gap, unknown or not applicable with a path or artifact. Compare the same component at both revisions. Count only inspected items with a defined denominator. Record verified improvements, regressions and remaining risks. Without a measured after-state, label expected benefits as proposals. Return a `data-memory` delta even when writing is unavailable.
