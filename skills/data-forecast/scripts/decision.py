"""Use the installed QA calculator on one frozen, equally weighted cohort."""
from pathlib import Path
import runpy

forecast = runpy.run_path(str(Path(__file__).resolve().parents[2] / "data-qa/scripts/check.py"))["forecast"]


def assess(case):
    expected, rows = case.get("population"), case.get("rows")
    if not expected or not rows:
        return "coverage_gap"
    population = {}
    for key, horizon in expected:
        if not isinstance(key, str) or not key.strip() or key in population or type(horizon) is not int or horizon < 1:
            return "coverage_gap"
        population[key] = horizon
    points = []
    missing = False
    for key, horizon, actual, base, candidate, available, origin in rows:
        if type(horizon) is not int or population.get(key) != horizon:
            return "coverage_gap"
        if type(available) is not int or type(origin) is not int:
            return "verify_time"
        if available > origin:
            return "late_input"
        if actual is None or base is None or candidate is None:
            missing = True
            continue
        points.append(dict(id=key, horizon=str(horizon), actual=actual, baseline=base,
                           candidate=candidate, segment="portfolio"))
    if missing or len(points) != len(population) or {p["id"] for p in points} != set(population):
        return "coverage_gap"
    metrics = forecast(dict(expected_ids=list(population), points=points))["by_horizon"]
    worse = sorted(int(r["horizon"]) for r in metrics if r["candidate_mae"] > r["baseline_mae"])
    if worse:
        return "regression:" + ",".join(map(str, worse))
    if all(r["candidate_mae"] < r["baseline_mae"] for r in metrics):
        return "lower_mae_all"
    return "inconclusive"
