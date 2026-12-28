"""Reconcile one recorded request revision with zero or more observed issues."""
from __future__ import annotations

from local_io import nonempty, timestamp
from ticket_contract import official_origin, strings, unique


def request_slots(intent):
    nonempty(intent.get("linear_workspace"), "destination workspace")
    request = intent["changes"]
    if set(request) - {"channel_ref", "thread_ref", "message_ref", "request_id", "request_revision",
                       "proposed_content", "intended_count", "link_only", "issues"}:
        raise ValueError("Unknown request field")
    for key in ("channel_ref", "thread_ref", "message_ref", "request_id", "proposed_content"):
        nonempty(request.get(key), key)
    for key in ("request_revision", "intended_count"):
        if type(request.get(key)) is not int or request[key] < 1:
            raise ValueError("Expected positive " + key)
    if type(request.get("link_only", False)) is not bool:
        raise ValueError("Invalid link_only")
    slots = unique(request.get("issues"), "issues")
    if len(slots) != request["intended_count"]:
        raise ValueError("Intended issue count differs from distinct proposed issues")
    for slot in slots.values():
        if not isinstance(slot.get("attributes"), dict):
            raise ValueError("Specify expected issue attributes")
        nonempty(slot["attributes"].get("title"), "proposed title")
    return {k: v["attributes"] for k, v in slots.items()}


def request_key(intent):
    request = intent["changes"]
    return (intent["workspace"], request["channel_ref"], request["message_ref"], request["request_id"])


def reconcile(intent, event, previous, since, until):
    """Fold incremental reads. Never count a Slack receipt as a tracker read."""
    slots = request_slots(intent)
    request = intent["changes"]
    rows = event.get("observations", [])
    decisions = event.get("decisions", [])
    if not isinstance(rows, list) or not isinstance(decisions, list) or not (rows or decisions):
        raise ValueError("Supply a correlated observation or explicit reconciliation")
    tracked = previous.get("observed_issues", {}).copy()
    notices = set(previous.get("notification_ids", []))
    excluded = set(previous.get("excluded", []))
    accepted = previous.get("accepted_differences", {}).copy()
    for row in rows:
        if not isinstance(row, dict) or row.get("workspace") != intent["linear_workspace"]:
            raise ValueError("Wrong observed workspace")
        for key in ("message_ref", "request_id", "request_revision"):
            if type(row.get(key)) is not type(request[key]) or row[key] != request[key]:
                raise ValueError("Observation does not match the current request revision")
        for key in ("source_ref", "correlation_ref", "issue_id"):
            nonempty(row.get(key), key)
        when = timestamp(row.get("observed_at"))
        if not when <= timestamp(row.get("extracted_at", row["observed_at"])) <= until or (since and when < since):
            raise ValueError("Observation outside request window")
        issue = row["issue_id"]
        if row.get("acquisition_channel") == "slack":
            notices.add(issue)
            continue
        if (not official_origin(row) or row.get("source_transport") == "slack"
                or row.get("system", "linear") != "linear" or not isinstance(row.get("fields"), dict)):
            raise ValueError("Confirmation requires inspected Linear fields")
        if "title" in row["fields"]:
            nonempty(row["fields"]["title"], "observed title")
        slot = row.get("slot_id")
        if slot is not None:
            nonempty(slot, "slot_id")
        attributes = slots.get(slot, {})
        missing = sorted(set(attributes) - set(row["fields"]))
        changed = sorted(k for k,v in attributes.items() if k in row["fields"]
                         and (type(row["fields"][k]) is not type(v) or row["fields"][k] != v))
        item = dict(slot=slot, differences=changed, missing=missing,
                    observed_values={k: row["fields"][k] for k in attributes if k in row["fields"]},
                    title=row["fields"].get("title"), observed_at=row["observed_at"])
        if issue in tracked:
            if slot != tracked[issue]["slot"] or when < timestamp(tracked[issue]["observed_at"]):
                raise ValueError("Conflicting or stale issue correlation")
            if when == timestamp(tracked[issue]["observed_at"]) and item != tracked[issue]:
                raise ValueError("Conflicting simultaneous readbacks")
            if item != tracked[issue]:
                accepted.pop(issue, None)
        tracked[issue] = item
    for decision in decisions:
        if not isinstance(decision, dict):
            raise ValueError("Invalid reconciliation decision")
        for key in ("source_ref", "reason", "issue_id"):
            nonempty(decision.get(key), key)
        issue = decision["issue_id"]
        if issue not in tracked and issue not in notices:
            raise ValueError("Unknown reconciliation target")
        if decision.get("action") == "exclude":
            excluded.add(issue)
        elif decision.get("action") == "accept_difference" and issue in tracked:
            fields = decision.get("fields")
            strings(fields, "accepted fields")
            if not fields or sorted(fields) != tracked[issue]["differences"]:
                raise ValueError("Decision does not cover observed differences")
            accepted[issue] = sorted(fields)
        else:
            raise ValueError("Unknown reconciliation action")
    actual = {i:r for i,r in tracked.items() if i not in excluded}
    unexpected = sorted(i for i,r in actual.items() if r["slot"] not in slots)
    unverified = sorted(notices - set(tracked) - excluded)
    confirmed, duplicates, differences = {}, {}, {}
    for slot in slots:
        ids = sorted(i for i, r in actual.items() if r["slot"] == slot)
        if len(ids) > 1:
            duplicates[slot] = ids
        for issue in ids:
            item = actual[issue]
            if item["differences"]:
                differences[issue] = item["differences"]
            if (len(ids) == 1 and not item["missing"]
                    and item["differences"] == accepted.get(issue, [])):
                confirmed[slot] = issue
    complete = len(confirmed) == len(slots) and not (unexpected or unverified or duplicates)
    return dict(status="confirmed" if complete else ("partially_completed" if actual else "uncertain"),
                confirmed_issues=confirmed, pending_slots=sorted(set(slots)-set(confirmed)),
                duplicates=duplicates, unexpected=unexpected, differences=differences,
                observed_issues=tracked, notification_ids=sorted(notices), unverified=unverified,
                excluded=sorted(excluded), accepted_differences=accepted)
