"""Two-arm Pearson sample ratio screen with a fixed allocation. Python 3.10+, synthetic JSON only."""
import argparse
import json
import sys
from math import erfc, sqrt


def evaluate(plan):
    if not isinstance(plan, dict) or set(plan) != {"a", "b", "share_a", "alpha"}:
        raise ValueError("Two independent arms")
    if any(type(plan[k]) is not int or plan[k] < 0 for k in ("a", "b")):
        raise ValueError("Nonnegative unique assignment counts required")
    for k in ("share_a", "alpha"):
        if type(plan[k]) not in (float, int) or not 0 < plan[k] < 1:
            raise ValueError("Provide an explicit probability")
    a, b, share = plan["a"], plan["b"], plan["share_a"]
    ea, eb = (a+b)*share, (a+b)*(1-share)
    if min(a, b, ea, eb) < 5 or a+b <= 13:
        return dict(status="INSUFFICIENT_FOR_APPROXIMATION", p_value=None)
    stat = (a-ea)**2/ea + (b-eb)**2/eb
    p = erfc(sqrt(stat/2))
    return dict(status="INVESTIGATE" if p <= plan["alpha"] else "NO_SRM_SIGNAL",
                expected=[ea, eb], chi_square=stat, p_value=p)


DEMO = dict(a=600, b=400, share_a=0.5, alpha=0.01)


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
