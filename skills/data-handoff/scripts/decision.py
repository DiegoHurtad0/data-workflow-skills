"""Check a draft against one [issue, contract, record, build, snapshot, domain]."""


def assess(case):
    binding = case.get("binding")
    if not isinstance(binding, list) or len(binding) != 6 or not all(
            isinstance(x, str) and x.strip() and x == x.strip() for x in binding):
        return "missing_binding"
    current = {}
    invalid = False
    results = case.get("results")
    if not isinstance(results, list):
        return "recheck"
    for row in results:
        if not isinstance(row, (list, tuple)) or len(row) != 3:
            invalid = True
            continue
        run, observed, result = row
        if observed != binding:
            continue
        if not isinstance(run, str) or not run.strip() or run != run.strip() or result not in ("pass", "fail"):
            invalid = True
            continue
        if current.setdefault(run, result) != result:
            return "conflict"
    if "required_runs" in case:
        required = case["required_runs"]
        if (not isinstance(required, list) or not required
                or not all(isinstance(k, str) and k and k.strip() == k for k in required)
                or len(set(required)) != len(required) or not set(required).issubset(current)):
            return "recheck"
    if "required_inputs" in case or "observed_inputs" in case:
        required = case.get("required_inputs")
        observed = case.get("observed_inputs")
        if (not isinstance(required, dict) or not isinstance(observed, dict)
                or not all(isinstance(x, str) and x and x == x.strip()
                           for pair in required.items() for x in pair)
                or required != observed):
            return "recheck"
    if invalid or not current or "fail" in current.values():
        return "recheck"
    return "draft_only"
