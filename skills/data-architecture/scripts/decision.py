"""Compare proposed interfaces as [grain, clock, unit, denominator]."""


def assess(case):
    rows = case.get("contracts")
    if (not isinstance(rows, list) or len(rows) < 2 or
            any(not isinstance(row, list) or len(row) != 4 or
                any(not isinstance(x, str) or not x.strip() or x.strip() != x for x in row) for row in rows)):
        return "clarify_contract"
    if any(row != rows[0] for row in rows[1:]):
        return "keep_separate"
    if case.get("compatibility") is not True or case.get("rollback") is not True:
        return "preserve_interface"
    return "trial_extraction"
