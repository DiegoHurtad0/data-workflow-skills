"""Assess one proposed field rename. Signatures use [name, type, clock, grain]."""


def assess(case):
    before, after, rev = (case.get(k) for k in ("before", "after", "revision"))
    for row in (before, after):
        if not isinstance(row, list) or len(row) != 4 or not all(
                isinstance(x, str) and x.strip() and x == x.strip() for x in row):
            return "verify_fields"
    if before[1:] != after[1:]:
        return "contract_change"
    if before[0] == after[0]:
        return "unchanged_signature"
    if not isinstance(rev, str) or not rev.strip() or case.get("migration") != [rev, before[0], after[0]]:
        return "add_remove"
    return "rename_supported"
