"""Read-only point test of a one-match tariff join on an exact base/head pair."""


def assess(case):
    pair = case.get("requested")
    if (not isinstance(pair, list) or len(pair) != 2 or not all(isinstance(x, str) and x.strip() for x in pair)
            or case.get("inspected") != pair):
        return "verify_revision"
    day, closed = case.get("day"), case.get("inclusive")
    if type(day) is not int or type(closed) is not bool or not isinstance(case.get("windows"), list):
        return "verify_interval"
    hits = 0
    for start, end in case["windows"]:
        if type(start) is not int or type(end) is not int or start >= end:
            return "verify_interval"
        hits += start <= day and (day <= end if closed else day < end)
    return "fanout" if hits > 1 else "one_match" if hits == 1 else "unmatched"
