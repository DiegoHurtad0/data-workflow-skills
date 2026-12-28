"""Check availability timestamps against expected shards and a declared age limit. Python 3.10+, synthetic JSON only."""
import argparse
import json
import sys
from datetime import datetime, timezone


def instant(s):
    if not isinstance(s, str) or "T" not in s:
        raise ValueError("Timestamp")
    t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if t.utcoffset() is None:
        raise ValueError("Timezone required")
    return t.astimezone(timezone.utc)


def evaluate(data):
    if not isinstance(data, dict) or set(data) != {"at", "expected", "watermarks", "max_age_s"}:
        raise ValueError("Fields")
    at, expected, marks, limit = instant(data["at"]), data["expected"], data["watermarks"], data["max_age_s"]
    if not isinstance(expected, list) or not expected or not isinstance(marks, dict):
        raise ValueError("Population")
    if not all(isinstance(x, str) and x.strip() and x == x.strip() for x in expected) or len(set(expected)) != len(expected):
        raise ValueError("Shard identity")
    if type(limit) is not int or limit < 0 or set(marks)-set(expected):
        raise ValueError("Unexpected coverage")
    status = []
    for shard in expected:
        if marks.get(shard) is None:
            status.append("MISSING")
            continue
        age = (at-instant(marks[shard])).total_seconds()
        status.append("FUTURE" if age < 0 else "STALE" if age > limit else "CURRENT")
    return dict(status_in_expected_order=status, all_current=all(s == "CURRENT" for s in status))


DEMO = dict(at="2026-01-01T12:00:00Z", expected=["a", "b", "c"], max_age_s=3600,
            watermarks={"a": "2026-01-01T11:58:00Z", "b": "2026-01-01T09:00:00Z"})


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
