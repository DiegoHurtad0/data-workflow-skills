"""Read-only scheduling over a reviewed project snapshot. No tracker writes or inferred permissions."""
from graphlib import CycleError, TopologicalSorter


def valid(key):
    return (isinstance(key, str) and bool(key) and key.strip() == key
            and key.casefold() not in {"n/a", "n/d", "unknown", "?", "pending", "sin definir"})


def priority(current, updates, owner):
    """Only the declared authority can revise the rank. Never choose between conflicting peers."""
    if not valid(owner):
        raise ValueError("Missing priority owner")
    versions = {}
    for term in [current, *updates]:
        if term["actor"] != owner:
            continue
        rev, rank = term["version"], term["rank"]
        if type(rev) is not int or rev < 1 or type(rank) is not int or rank < 0:
            raise ValueError("Invalid priority version or rank")
        versions.setdefault(rev, set()).add(rank)
    if not versions or current["actor"] != owner:
        raise ValueError("No verified priority")
    latest = max(versions)
    if len(versions[latest]) != 1:
        return None
    return dict(actor=owner, version=latest, rank=next(iter(versions[latest])))


def plan(items, capacity):
    """Single project. Ranks increase from zero. One slice per selected ticket, no same-round unlock."""
    if type(capacity) is not int or capacity < 0:
        raise ValueError("Provide a nonnegative capacity")
    index = {}
    for item in items:
        key, parents = item["id"], item["needs"]
        if (not valid(key) or key in index or not isinstance(parents, list)
                or not all(map(valid, parents)) or len(parents) != len(set(parents))
                or type(item["rank"]) is not int or item["rank"] < 0
                or type(item["arrival"]) is not int or item["arrival"] < 0
                or item["state"] not in {"open", "partial", "pass", "fail", "hold"}):
            raise ValueError("Invalid or duplicate ticket")
        index[key] = item
    graph = {k: x["needs"] for k, x in index.items()}
    if any(p not in index for parents in graph.values() for p in parents):
        raise ValueError("Resolve missing dependencies before scheduling")
    try:
        order = list(TopologicalSorter(graph).static_order())
    except CycleError as exc:
        raise ValueError("Resolve dependency cycle") from exc

    # Completion only counts if every predecessor is current and the exact inputs still match.
    current, stale, waiting, ready = {}, [], {}, []
    for key in order:
        row = index[key]
        missing = sorted(p for p in row["needs"] if p not in current)
        if row["state"] in {"hold", "fail"}:
            waiting[key] = [row["state"]]
            continue
        if row["state"] in {"pass", "partial"}:
            if missing or row.get("inputs") != {p: current[p] for p in row["needs"]}:
                stale.append(key)
            elif row["state"] == "pass":
                if not valid(row.get("artifact")):
                    raise ValueError("No artifact for passed ticket")
                current[key] = row["artifact"]
                continue
        if missing:
            waiting[key] = missing
        else:
            ready.append(key)
    # Carry urgency back to unfinished prerequisites without rewriting their official rank.
    effective = {k: v["rank"] for k, v in index.items()}
    for key in reversed(order):
        if key in current or index[key]["state"] in {"hold", "fail"}:
            continue
        for parent in graph[key]:
            if parent not in current and index[parent]["state"] not in {"hold", "fail"}:
                effective[parent] = min(effective[parent], effective[key])
    ready.sort(key=lambda k: (effective[k], index[k]["arrival"], k))
    return dict(selected=ready[:capacity], queued=ready[capacity:], waiting=waiting, effective=effective,
                stale=sorted(stale), current=current)


def agreement(requests, resolutions, owner):
    """Resolve one reviewed issue, scope and question. Source actors are verified by the caller."""
    if not valid(owner):
        raise ValueError("Missing decision owner")
    choices = {}
    for row in requests:
        key, value = row["id"], row["value"]
        if not valid(key) or not valid(value) or choices.setdefault(key, value) != value:
            raise ValueError("Invalid request or reused request ID")
    answers = set()
    for row in resolutions:
        refs = row["covers"]
        if not isinstance(refs, list) or not all(map(valid, refs)) or not valid(row["value"]):
            raise ValueError("Invalid resolution")
        if row["actor"] == owner and choices and set(refs) == set(choices):
            answers.add(row["value"])
    if len(answers) == 1:
        return dict(status="resolved", value=next(iter(answers)))
    if len(answers) > 1 or len(set(choices.values())) > 1:
        return dict(status="conflict", value=None)
    return dict(status="pending", value=None)
