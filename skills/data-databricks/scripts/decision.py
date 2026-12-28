"""Reconcile one stream epoch and batch. No checkpoint, job or storage access."""


def assess(case):
    epoch, batch = case.get("epoch"), case.get("batch")
    targets = case.get("targets")
    if (not isinstance(epoch, str) or not epoch.strip() or epoch.strip() != epoch
            or type(batch) is not int or batch < 0
            or not isinstance(targets, list) or not targets or not all(
                isinstance(t, str) and t.strip() == t and t and "," not in t for t in targets)
            or len(targets) != len(set(targets))):
        return "reconcile"
    state = {}
    receipts = case.get("receipts")
    if not isinstance(receipts, list):
        return "reconcile"
    for receipt in receipts:
        if not isinstance(receipt, (list, tuple)) or len(receipt) != 4:
            return "reconcile"
        name, generation, number, result = receipt
        if (type(number) is not int or number < 0 or not isinstance(generation, str)
                or not generation or generation.strip() != generation):
            return "reconcile"
        if (generation, number) != (epoch, batch):
            continue
        if name not in targets or result not in ("done", "missing") or state.setdefault(name, result) != result:
            return "reconcile"
    if set(state) != set(targets):
        return "reconcile"
    missing = {k for k, v in state.items() if v == "missing"}
    if not missing:
        return "no_replay"
    safe = case.get("retry_safe")
    if not isinstance(safe, list) or not missing.issubset(safe):
        return "verify_idempotency"
    return "plan:" + ",".join(sorted(missing))
