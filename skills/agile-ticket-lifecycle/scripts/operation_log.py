"""Offline planning and reconciliation. This module never dispatches requests."""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys

from local_io import atomic_json, locked, nonempty, now_iso, read_json, timestamp
from ticket_contract import official_origin, strings
import slack_requests

COMMENTS = ("add_comment", "reply_comment")
CREATIONS = ("create_issue", "slack_create")
TRANSITIONS = ("transition", "close", "reopen")
TYPES = (*CREATIONS, *COMMENTS, *TRANSITIONS, "link_related", "update_issue")
ACTIVE = ("attempted", "uncertain", "partially_completed")
LEGACY = ("draft", "authorized", "sent_unknown", "confirmed", "rejected")
EVENT_KEYS = {
    "authorized": {"source_ref", "scope", "digest"},
    "attempted": {"attempt_id", "preflight"},
    "uncertain": {"reason"}, "cancelled": {"reason"}, "superseded": {"reason"},
    "rejected": {"reason", "receipt"}, "readback": {"result", "result_id"},
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    payload = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode()).hexdigest()


def scope(intent):
    return dict(system=intent["system"], workspace=intent["workspace"], type=intent["type"],
                issue_id=intent.get("issue_id"), fields=sorted(intent["changes"]))


def observation(row, intent, *, since=None, until=None, search=False):
    require(isinstance(row, dict) and official_origin(row) and row.get("source_transport") != "slack",
            "Inspected tracker read required")
    nonempty(row.get("source_ref"), "read source")
    require(row.get("system", "linear") == "linear", "Wrong read source system")
    expected = intent.get("linear_workspace", intent["workspace"])
    require(row.get("workspace") == expected, "Wrong target workspace")
    if not search:
        nonempty(row.get("issue_id"), "issue ID")
        if intent.get("issue_id"):
            require(row["issue_id"] == intent["issue_id"], "Wrong stable issue ID")
        require(isinstance(row.get("fields"), dict), "Read must include fields")
    at = timestamp(row.get("observed_at"))
    extracted = timestamp(row.get("extracted_at", row["observed_at"]))
    require(at <= extracted and (since is None or since <= at) and (until is None or extracted <= until),
            "Stale or future read")
    if "revision" in row:
        nonempty(row["revision"], "source revision")
    return row


def expected_fields(intent):
    """Compute the approved delta from the recorded preimage. Never infer a replacement."""
    changes = intent["changes"]
    fields = intent["before"]["fields"]
    modes = intent.get("modes", {})
    require(isinstance(modes, dict) and set(modes) <= set(changes), "Unexpected edit mode")
    result = {}
    for name, value in changes.items():
        nonempty(name, "field")
        require(name in fields, "Read affected fields before planning")
        old = fields[name]
        mode = modes.get(name, "set")
        if name in ("labels", "related_ids"):
            strings(old, name)
            strings(value, name)
            require(mode in ("add", "replace") and len(set(value)) == len(value), "Explicit collection mode required")
            if mode == "add":
                value = list(dict.fromkeys(old + value))
            if set(value) == set(old):
                continue
        elif name == "description":
            require(isinstance(old, str), "Read full prior description")
            if mode == "patch":
                require(isinstance(value, dict) and set(value) == {"find", "replace"}, "Exact text patch required")
                nonempty(value["find"], "unique fragment")
                require(old.count(value["find"]) == 1 and isinstance(value["replace"], str), "Ambiguous patch")
                value = old.replace(value["find"], value["replace"], 1)
            else:
                require(mode == "replace" and isinstance(value, str), "Explicit description replacement required")
        else:
            require(mode == "set", "Unsupported field edit mode")
        if digest(value) != digest(old):
            result[name] = value
    require(not result or set(result) == set(changes), "Remove unchanged fields from the intent")
    return result


def plan(intent):
    require(isinstance(intent, dict) and intent.get("type") in TYPES, "Unknown operation type")
    kind = intent["type"]
    allowed = {"type", "system", "workspace", "changes", "group_id", "evidence_refs"}
    if kind not in CREATIONS:
        allowed.update(("issue_id", "before"))
    if kind == "reply_comment":
        allowed.add("parent_id")
    if kind in ("update_issue", "link_related"):
        allowed.add("modes")
    if kind == "slack_create":
        allowed.add("linear_workspace")
    require(set(intent) <= allowed, "Unknown intent field")
    require(intent.get("system") == ("slack" if kind == "slack_create" else "linear"), "Wrong target system")
    nonempty(intent.get("workspace"), "workspace")
    if "group_id" in intent:
        nonempty(intent["group_id"], "group")
    strings(intent.get("evidence_refs"), "evidence_refs")
    require(intent["evidence_refs"], "Supporting source required")
    values = intent.get("changes")
    require(isinstance(values, dict) and values, "Intended changes required")
    if kind == "slack_create":
        return slack_requests.request_slots(intent)
    if kind == "create_issue":
        nonempty(values.get("title"), "creation title")
        return values
    nonempty(intent.get("issue_id"), "issue ID")
    previous = observation(intent.get("before"), intent)["fields"]
    if kind in COMMENTS:
        require(set(values) == {"body"}, "Comment body only")
        nonempty(values["body"], "comment body")
        if kind == "reply_comment":
            nonempty(intent.get("parent_id"), "reply target")
        require(isinstance(previous.get("comments"), list), "Read relevant existing comments")
        if kind == "reply_comment":
            require(any(isinstance(row, dict) and row.get("id") == intent["parent_id"]
                        for row in previous["comments"]), "Read the target comment before replying")
        if matching_comments(previous["comments"], intent):
            return {}
        return values
    if kind in TRANSITIONS:
        require(set(values) == {"status_id"}, "Specify only the exact target state")
        nonempty(values["status_id"], "target state")
    elif kind == "link_related":
        require(set(values) == {"related_ids"} and intent.get("modes") == {"related_ids":"add"},
                "Link requires an additive relation")
    else:
        require(set(values) <= {"title", "description", "labels", "priority", "assignee_id", "project_id",
                                "team_id", "parent_id", "due_date"}, "Unsupported issue fields")
    return expected_fields(intent)


def matching_comments(rows, intent):
    result = []
    for item in rows:
        require(isinstance(item, dict), "Malformed comment")
        nonempty(item.get("id"), "comment ID")
        nonempty(item.get("body"), "comment body")
        if item["body"] == intent["changes"]["body"] and item.get("parent_id") == intent.get("parent_id"):
            result.append(item["id"])
    return result


def before_attempt(intent, event, since, until):
    search = intent["type"] in CREATIONS
    fresh = observation(event.get("preflight"), intent, since=since, until=until, search=search)
    if search:
        require(fresh.get("matches") == [] and fresh.get("query_digest") == digest(intent["changes"]),
                "Inspect duplicate candidates for this request before creation")
        return
    old = intent["before"]
    if "revision" in old:
        require(old["revision"] == fresh.get("revision"), "Source revision conflict")
    require(digest(fresh["fields"]) == digest(old["fields"]), "Read values changed since planning")
    caps = fresh.get("capabilities", [])
    strings(caps, "capabilities")
    for key, mode in intent.get("modes", {}).items():
        if mode in ("patch", "add"):
            require(key + "." + mode in caps, "Required edit capability not evidenced")
        elif mode == "replace":
            require(not {key+".add", key+".patch"}.intersection(caps), "Prefer available narrow edit")


def readback(intent, event, since, until):
    result = observation(event.get("result"), intent, since=since, until=until)
    values = result["fields"]
    kind = intent["type"]
    if kind in COMMENTS:
        ids = matching_comments(values.get("comments", []), intent)
        previous = intent["before"]["fields"]
        kept = all(row in values.get("comments", []) for row in previous["comments"])
        kept = kept and all(k in values and digest(values[k]) == digest(v)
                            for k, v in previous.items() if k != "comments")
        ok = ids == [event.get("result_id")] and set(ids).isdisjoint(
            row["id"] for row in intent["before"]["fields"]["comments"])
        return dict(status="confirmed" if ok and kept else "uncertain", matching_ids=ids)
    expected = plan(intent)
    if kind == "create_issue":
        require(event.get("result_id") == result["issue_id"], "Creation needs exact observed result ID")
    before = intent.get("before", {}).get("fields", {})
    def matches(k, v):
        if k not in values:
            return False
        if k in ("labels", "related_ids"):
            strings(values[k], k)
            return sorted(v) == sorted(values[k])
        return digest(values[k]) == digest(v)
    confirmed = sorted(k for k, v in expected.items() if matches(k, v))
    missing = sorted(set(expected) - set(confirmed))
    conflicts = sorted(k for k, v in before.items() if k not in expected and not matches(k, v))
    status = "confirmed" if not missing and not conflicts else ("partially_completed" if confirmed else "uncertain")
    return dict(status=status, confirmed_fields=confirmed, unresolved_fields=missing, conflicts=conflicts,
                issue_id=result["issue_id"])


def replay(op, cutoff=None):
    """Derive status by replay. A status string is never proof of authorization."""
    require(isinstance(op, dict) and type(op.get("operation_version")) is int and op["operation_version"] == 1,
            "Invalid operation contract")
    require(set(op) <= {"operation_version", "id", "intent", "digest", "events", "status"},
            "Unknown operation metadata")
    nonempty(op.get("id"), "operation ID")
    intent = op.get("intent")
    changes = plan(intent)
    require(op.get("digest") == digest([op["id"], intent]), "Content changed. New draft required")
    require(isinstance(op.get("events"), list), "Missing operation history")
    until = cutoff or timestamp(now_iso())
    last = None
    if "before" in intent:
        before = intent["before"]
        last = timestamp(before.get("extracted_at", before["observed_at"]))
        require(last <= until, "Future preimage")
    state = dict(status="draft") if changes else dict(status="cancelled", reason="no_op")
    attempt_id = None
    attempted_at = None
    slack = intent["type"] == "slack_create"
    link_only = slack and intent["changes"].get("link_only", False)
    for event in op["events"]:
        require(isinstance(event, dict), "Event must be an object")
        kind, current = event.get("kind"), state["status"]
        allowed = {"observations", "decisions"} if slack and kind == "readback" else EVENT_KEYS.get(kind, set())
        require(set(event) <= allowed | {"kind", "at"}, "Unexpected operation event fields")
        at = timestamp(event.get("at"))
        require((last is None or last <= at) and at <= until, "Operation event outside cutoff or order")
        if kind == "readback" and slack and (current in ACTIVE or current == "confirmed"
                                             or (link_only and current == "draft")):
            state = slack_requests.reconcile(intent, event, state, attempted_at, at)
        elif kind == "authorized" and current == "draft" and not link_only:
            nonempty(event.get("source_ref"), "authorization source")
            require(event.get("scope") == scope(intent) and event.get("digest") == op["digest"],
                    "Authorization must match operation, target, fields and content")
            state = dict(status=kind)
        elif kind == "attempted" and current == "authorized":
            attempt_id = event.get("attempt_id")
            nonempty(attempt_id, "attempt ID")
            before_attempt(intent, event, last, at)
            attempted_at = at
            state = dict(status=kind)
        elif kind in ("cancelled", "superseded", "rejected") and current in ("draft", "authorized"):
            nonempty(event.get("reason"), "disposition reason")
            state = dict(status=kind, reason=event["reason"])
        elif kind == "uncertain" and current == "attempted":
            nonempty(event.get("reason"), "uncertainty reason")
            state = dict(status=kind, reason=event["reason"])
        elif kind == "rejected" and current in ("attempted", "uncertain") and attempted_at and not slack:
            receipt = observation(event.get("receipt"), intent, since=attempted_at, until=at,
                                  search=intent["type"] in CREATIONS)
            require(receipt.get("applied") is False and receipt.get("attempt_id") == attempt_id,
                    "Rejection requires a definite negative result for this attempt")
            nonempty(event.get("reason"), "rejection reason")
            state = dict(status=kind, reason=event["reason"])
        elif kind == "readback" and current in ACTIVE:
            result = readback(intent, event, last, at)
            if state.get("issue_id"):
                require(result["issue_id"] == state["issue_id"], "Conflicting issue readback")
            require(set(state.get("confirmed_fields", [])) <= set(result.get("confirmed_fields", [])),
                    "Readback contradicts an earlier partial success")
            state = result
        else:
            raise ValueError("Invalid operation transition from " + current)
        last = at
    return state


def draft(key, intent):
    op = dict(operation_version=1, id=key, intent=deepcopy(intent), digest=digest([key, intent]), events=[])
    op["status"] = replay(op)["status"]
    return op


def advance(op, event):
    require(replay(op)["status"] == op.get("status"), "Forged prior state")
    result = deepcopy(op)
    result["events"].append(deepcopy(event))
    result["status"] = replay(result)["status"]
    return result


def duplicate_keys(intent):
    if intent["type"] == "slack_create":
        if intent["changes"].get("link_only"):
            return []
        return [(intent["linear_workspace"], "create", fields["title"].strip().casefold())
                for fields in slack_requests.request_slots(intent).values()]
    if intent["type"] == "create_issue":
        return [(intent["workspace"], "create", intent["changes"]["title"].strip().casefold())]
    return [(intent["workspace"], intent["issue_id"], intent["type"],
             intent.get("parent_id"), digest(intent["changes"]))]


def summary(operations, *, cutoff=None, identity=None):
    require(isinstance(operations, list), "Expected operation list")
    reports, groups, active, attempts = {}, {}, set(), set()
    legacy, revisions = [], {}
    for op in operations:
        require(isinstance(op, dict), "Invalid operation")
        if "operation_version" not in op:
            require(op.get("status") in LEGACY, "Invalid remote write status")
            if op["status"] == "confirmed":
                nonempty(op.get("confirmation_ref"), "confirmed remote write reference")
            legacy.append(dict(id=op.get("id"), reported_status=op["status"], actionable=False))
            continue
        result = replay(op, cutoff)
        key, intent = op["id"], op["intent"]
        require(key not in reports and result["status"] == op.get("status"), "Duplicate ID or forged status")
        if identity is not None:
            require(intent.get("issue_id") == identity["issue_id"] and intent["workspace"] == identity["workspace"]
                    and intent["system"] == identity["system"], "Use a separate journal for new or other issues")
        reports[key] = result
        if intent["type"] == "slack_create":
            source = slack_requests.request_key(intent)
            version = intent["changes"]["request_revision"]
            if source in revisions:
                old, status = revisions[source]
                require(version > old and status in ("superseded", "cancelled", "rejected"),
                        "Reconcile or supersede the existing message revision first")
            revisions[source] = (version, result["status"])
        if "group_id" in intent:
            groups.setdefault(intent["group_id"], []).append(result["status"])
        for event in op["events"]:
            if event["kind"] == "attempted":
                require(event["attempt_id"] not in attempts, "Repeated attempt ID")
                attempts.add(event["attempt_id"])
        if (result["status"] not in ("cancelled", "superseded", "rejected")
                and (result["status"] != "confirmed" or intent["type"] in (*COMMENTS, *CREATIONS))):
            for match in duplicate_keys(intent):
                if match in active:
                    raise ValueError("Possible duplicate operation. Reconcile existing result")
                active.add(match)
        if intent["type"] == "slack_create":
            # A bot can change a title. Keep the observed title as a second
            # duplicate candidate, including confirmed links to existing issues.
            for row in result.get("observed_issues", {}).values():
                if row.get("title"):
                    active.add((intent["linear_workspace"], "create", row["title"].strip().casefold()))
    def group_status(states):
        if len(set(states)) == 1:
            return states[0]
        if "confirmed" in states or "partially_completed" in states:
            return "partially_completed"
        return "unresolved"
    return dict(operations=reports, legacy=legacy,
                groups={key:group_status(states) for key, states in groups.items()})


def validate_changes(previous, proposed, **kwargs):
    """Require a prefix of unchanged intents and append-only event streams."""
    summary(proposed, **kwargs)
    require(len(previous) <= len(proposed), "Cannot drop pending operations")
    for index, new in enumerate(proposed):
        if index >= len(previous):
            require("operation_version" in new and not new["events"], "Start with a versioned draft")
            continue
        old = previous[index]
        if "operation_version" not in old:
            require(digest(old) == digest(new), "Preserve legacy operation for manual reconciliation")
            continue
        require("operation_version" in new, "Cannot downgrade an operation to legacy")
        require(old["id"] == new.get("id") and old["digest"] == new.get("digest"), "Changed intent or order")
        n = len(old["events"])
        require(n <= len(new["events"]) <= n+1 and digest(new["events"][:n]) == digest(old["events"]),
                "Operation history is append-only, one observation at a time")
        if len(new["events"]) > n and new["events"][-1]["kind"] in ("authorized", "attempted"):
            require(not any("operation_version" not in item and item.get("status") == "sent_unknown"
                            for item in previous), "Resolve prior uncertain legacy operations before proceeding")


def record(path, expected_revision, operation):
    """One coordinating local journal, including pre-creation requests."""
    with locked(path.with_suffix(path.suffix + ".lock")):
        data = read_json(path) if path.exists() else dict(journal_version=1, revision=0, pending_remote_changes=[])
        require(type(data.get("journal_version")) is int and data["journal_version"] == 1
                and "schema_version" not in data, "Wrong journal format")
        require(type(expected_revision) is int and data["revision"] == expected_revision, "Revision conflict")
        previous = data["pending_remote_changes"]
        summary(previous)
        updated = deepcopy(previous)
        index = next((i for i, item in enumerate(previous) if item.get("id") == operation["id"]), None)
        if index is None:
            updated.append(operation)
        else:
            require(digest(updated[index]) != digest(operation), "Operation already recorded")
            updated[index] = operation
        validate_changes(previous, updated)
        data.update(revision=expected_revision+1, pending_remote_changes=updated)
        atomic_json(path, data)
        return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("journal", type=Path)
    parser.add_argument("--record", type=Path, help="Local operation JSON with one additional event or new draft")
    parser.add_argument("--expected-revision", type=int)
    args = parser.parse_args()
    try:
        if args.record:
            require(args.record.resolve() != args.journal.resolve(), "Use a separate operation file")
            data = record(args.journal, args.expected_revision, read_json(args.record))
        else:
            data = read_json(args.journal)
            require(data.get("journal_version") == 1, "Expected local operation journal")
        print(json.dumps(dict(revision=data["revision"], **summary(data["pending_remote_changes"])), indent=2))
    except (ValueError, TypeError, KeyError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2)


if __name__ == "__main__":
    main()
