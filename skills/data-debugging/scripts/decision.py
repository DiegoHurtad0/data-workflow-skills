"""Compare row multisets at consecutive checkpoints of a grain-preserving path."""
from collections import Counter


def assess(case):
    stages = case.get("stages")
    if not stages or len(stages) < 2 or stages[0] is None:
        return "incomplete"
    last = 0
    gap = False
    for index, rows in enumerate(stages):
        if rows is None:
            gap = True
            continue
        if not isinstance(rows, list) or any(not isinstance(row, list) or len(row) != 2
                                              or not row[0] or type(row[1]) is not int for row in rows):
            return "incomplete"
        current = Counter(tuple(r) for r in rows)
        if not index:
            baseline = current
        elif current != baseline:
            return f"interval:{last}-{index}"
        last = index
    return "incomplete" if gap else "no_divergence"
