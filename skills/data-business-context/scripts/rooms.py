"""Aggregate room nights under a single illustrative contract. Python 3.10+, synthetic JSON only."""
import argparse
import json
import sys
from datetime import date
from decimal import Decimal, ROUND_HALF_UP


def ratio(n, d):
    if not d:
        return None
    return str((Decimal(n) / Decimal(d)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def evaluate(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("No population")
    seen = set()
    currencies = set()
    revenue = sold = available = 0
    for r in rows:
        if not isinstance(r, dict) or set(r) != {"property", "stay", "currency", "sold", "available", "cents"}:
            raise ValueError("Grain")
        key = r["property"], date.fromisoformat(r["stay"])
        if key in seen or not isinstance(key[0], str) or not key[0].strip() or key[0] != key[0].strip():
            raise ValueError("Duplicate or empty property day")
        seen.add(key)
        currency = r["currency"]
        if not isinstance(currency, str) or len(currency) != 3 or not currency.isalpha() or not currency.isupper():
            raise ValueError("Currency")
        currencies.add(currency)
        if len(currencies) != 1 or any(type(r[k]) is not int or r[k] < 0 for k in ("sold", "available", "cents")):
            raise ValueError("Contract")
        if r["sold"] > r["available"] or (not r["sold"] and r["cents"]):
            raise ValueError("Outside this example contract")
        sold += r["sold"]
        available += r["available"]
        revenue += r["cents"]
    return dict(currency=currencies.pop(), occupancy_pct=ratio(sold*100, available),
                adr=ratio(revenue, sold*100), revpar=ratio(revenue, available*100))


DEMO = [dict(property="A", stay="2026-01-10", currency="USD", sold=5, available=10, cents=50000),
        dict(property="B", stay="2026-01-10", currency="USD", sold=90, available=100, cents=720000)]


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
