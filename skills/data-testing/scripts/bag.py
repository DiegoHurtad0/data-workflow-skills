"""Compare two multisets of flat JSON rows with exact types. Python 3.10+, synthetic JSON only."""
import argparse
import json
import sys
from collections import Counter


def bag(rows):
    if not isinstance(rows, list):
        raise ValueError("Expected list")
    result = Counter()
    for row in rows:
        if not isinstance(row, dict) or not row or any(isinstance(v, (dict, list)) for v in row.values()):
            raise ValueError("Flat rows only")
        result[json.dumps(row, sort_keys=True, allow_nan=False)] += 1
    return result


def evaluate(data):
    if not isinstance(data, dict) or set(data) != {"expected", "actual"}:
        raise ValueError("Expected two collections")
    left, right = bag(data["expected"]), bag(data["actual"])
    return dict(same_rows=left == right, missing=sum((left-right).values()),
                excess=sum((right-left).values()))


DEMO = dict(expected=[dict(key=x) for x in "AAB"], actual=[dict(key=x) for x in "ABB"])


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
