"""Paired changes in runtime and comparable units. Python 3.10+, synthetic JSON only."""
import argparse
import json
import sys
from math import isfinite
from statistics import median


def evaluate(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("No observations")
    seen = set()
    times, units = [], []
    measures = {"baseline_s", "candidate_s", "baseline_units", "candidate_units"}
    for r in rows:
        if not isinstance(r, dict) or set(r) != measures | {"id", "matched", "equivalent"}:
            raise ValueError("Pair fields")
        if (not isinstance(r["id"], str) or not r["id"].strip()
                or r["id"] != r["id"].strip() or r["id"] in seen):
            raise ValueError("Pair ID")
        seen.add(r["id"])
        if r["matched"] is not True or r["equivalent"] is not True:
            raise ValueError("No comparable evidence")
        for field in measures:
            if type(r[field]) not in (float, int) or not isfinite(r[field]) or r[field] <= 0:
                raise ValueError("Expected finite positive measurements")
        times.append(100 * (r["baseline_s"] - r["candidate_s"]) / r["baseline_s"])
        units.append(100 * (r["candidate_units"] - r["baseline_units"]) / r["baseline_units"])
    return dict(pairs=len(seen), median_time_saved_pct=median(times),
                min_time_saved_pct=min(times), max_time_saved_pct=max(times),
                median_usage_change_pct=median(units))


DEMO = [dict(id=str(i), baseline_s=a, candidate_s=b, baseline_units=10,
             candidate_units=12, matched=True, equivalent=True)
        for i, (a, b) in enumerate([(100, 80), (90, 81), (110, 77)])]


def unique_keys(pairs):
    if len(pairs) != len(dict(pairs)):
        raise ValueError("Duplicate JSON key")
    return dict(pairs)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--demo", action="store_true", help="Use the built-in synthetic example instead of stdin")
    try:
        payload = DEMO if cli.parse_args().demo else json.load(sys.stdin, object_pairs_hook=unique_keys)
        print(json.dumps(evaluate(payload), allow_nan=False, indent=2))
    except (ValueError, TypeError, KeyError, ArithmeticError):
        sys.exit("Invalid or unsupported fixture. Check the guide. No result produced.")
