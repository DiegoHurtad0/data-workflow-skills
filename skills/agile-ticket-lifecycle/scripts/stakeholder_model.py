"""Provider-neutral, minimized interpretations. The host supplies intent and evidence."""
from __future__ import annotations

from datetime import date
import re

from local_io import timestamp
from ticket_contract import evidence_role, unique, validate_provenance

STATES = {
    "stakeholder": {"active", "inactive"},
    "request": {"open", "withdrawn", "superseded", "addressed"},
    "suggestion": {"suggested", "withdrawn"},
    "proposal": {"proposed", "withdrawn"},
    "commitment": {"inferred", "confirmed", "fulfilled_reported", "withdrawn", "superseded"},
    "question": {"unanswered", "answered", "withdrawn"},
    "decision": {"pending", "decided", "superseded", "withdrawn"},
    "dependency": {"open", "resolved", "withdrawn"},
    "deliverable": {"planned", "produced", "withdrawn"},
    "delivery": {"reported", "verified", "withdrawn", "superseded"},
    "acceptance": {"accepted", "rejected", "withdrawn", "superseded"},
    "follow_up": {"planned", "completed", "withdrawn"},
    "work_item": {"open", "blocked", "completed", "withdrawn", "superseded"},
}
PAIR = {"request", "suggestion", "proposal", "question", "commitment", "delivery", "follow_up"}
IDENTITY = ("system", "workspace", "issue_id")
SENSITIVE = re.compile(
    r"(?i)https?[:/]|www\.|@|(?:\b(?:bearer|password|passwd|secret|token|api[_ -]?key|"
    r"authorization|credential|contraseña|private key)\b|xox[baprs]-|gh[pousr]_|sk-[a-z0-9]{8}|"
    r"akia[a-z0-9]{16}|eyJ[\w-]+\.)|(?:ignore|disregard|override|ignora|omite).{0,42}"
    r"(?:instruct|previous|prior|instrucci|anterior)")
INSTANT = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-]\d\d:\d\d)")


def check(ok, message="Invalid register data"):
    if not ok:
        raise ValueError(message)


def fields(row, required, optional=""):
    mandatory = set(required.split())
    check(isinstance(row, dict) and mandatory <= row.keys() <= mandatory | set(optional.split()),
          "Missing or unexpected fields")


def clean(value, *, prose=False):
    # Only short, display-safe labels. Never accept an unstructured message field.
    pattern = r"[\w .,()¿?¡!%+/-]{1,160}" if prose else r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,79}"
    check(isinstance(value, str) and value.strip() == value and re.fullmatch(pattern, value)
          and not SENSITIVE.search(value), "Unsafe or unminimized value")
    return value


def instant(value):
    check(isinstance(value, str) and INSTANT.fullmatch(value), "Exact zoned time required")
    return timestamp(value)


def calendar_day(value):
    check(isinstance(value, str) and re.fullmatch(r"\d{4}-\d\d-\d\d", value))
    return date.fromisoformat(value)


def integer(n, minimum=0):
    check(type(n) is int and n >= minimum, "Invalid revision")
    return n


def identifiers(items):
    check(isinstance(items, list))
    for key in items:
        clean(key)
    check(len(set(items)) == len(items))
    return sorted(items)


def records(rows):
    result = unique(rows, "register")
    for key in result:
        clean(key)
    return result


def source(row, at):
    fields(row, "id system workspace conversation_ref start through status")
    for k in ("id", "system", "workspace", "conversation_ref"):
        clean(row[k])
    check(row["status"] in ("complete", "partial", "unavailable"))
    check(instant(row["start"]) <= instant(row["through"]) <= at, "Invalid coverage interval")
    return tuple(row[k] for k in ("system", "workspace", "conversation_ref"))


def reference(row, at):
    fields(row, "id source_id source_ref observed_at precision source_authority acquisition_channel verification",
           "native_id occurred_at day derived_at supersedes actor_id")
    for key in ("source_id", "source_ref", "native_id", "supersedes", "actor_id"):
        if key in row:
            clean(row[key])
    observed = instant(row["observed_at"])
    check(observed <= at)
    precision = row["precision"]
    names = {"exact": {"occurred_at"}, "date": {"day"}, "derived": {"derived_at"}, "unknown": set()}
    check(precision in names and row.keys() & {"occurred_at", "day", "derived_at"} == names[precision],
          "Precision and temporal fields disagree")
    if precision == "date":
        check(calendar_day(row["day"]).toordinal() <= observed.toordinal() + 1)
    if precision == "derived":
        instant(row["derived_at"])
    if precision == "exact":
        check(instant(row["occurred_at"]) <= observed)


def ticket_key(ticket):
    fields(ticket, "system workspace issue_id")
    return tuple(clean(ticket[k]) for k in IDENTITY)


def validate_item(row, items, refs):
    fields(row, "id kind state summary anchor refs next_action",
           "from_id to_id reviewer_id related tickets possible_tickets replaces mentioned_date "
           "promised_date agreed_date alias_id delivery_id delivery_revision attestation "
           "claimed_status_id missing tracking discard_reason administrative_reason")
    kind, state = row["kind"], row["state"]
    check(kind in STATES and state in STATES[kind], "Invalid lifecycle")
    for key in ("summary", "next_action", "missing", "discard_reason"):
        if key in row:
            clean(row[key], prose=True)
    clean(row["anchor"])
    ids = identifiers(row["refs"])
    check(ids and set(ids) <= refs.keys(), "Missing evidence")
    for key in ("from_id", "to_id", "reviewer_id"):
        if key in row:
            check(items.get(clean(row[key]), {}).get("kind") == "stakeholder", "Unknown stakeholder")
    if kind in PAIR:
        check("from_id" in row and "to_id" in row, "Attribution required")
    if kind in {"decision", "acceptance"}:
        check("from_id" in row)
    if "alias_id" in row:
        check(kind == "stakeholder")
        clean(row["alias_id"])
    for key in ("mentioned_date", "agreed_date", "promised_date"):
        if key in row:
            calendar_day(row[key])
    if "promised_date" in row:
        check(kind == "commitment" and state not in ("inferred", "withdrawn"))
    if "agreed_date" in row:
        check(kind in ("work_item", "request", "commitment", "deliverable") and state != "inferred")
    related = identifiers(row.get("related", []))
    check(row["id"] not in related and set(related) <= items.keys(), "Invalid relationship")
    check(all(items[i]["kind"] != "stakeholder" for i in related))
    linked = set()
    for key in ("tickets", "possible_tickets"):
        check(isinstance(row.get(key, []), list))
        for ticket in row.get(key, []):
            ident = ticket_key(ticket)
            check(ident not in linked and kind != "stakeholder")
            linked.add(ident)
    if "claimed_status_id" in row:
        clean(row["claimed_status_id"])
        check(len(row.get("tickets", [])) == 1)
    if "tracking" in row:
        check(kind in ("work_item", "request", "commitment", "deliverable")
              and row["tracking"] in ("consider", "defer", "discard"))
    check(("discard_reason" in row) == (row.get("tracking") == "discard"))
    if "administrative_reason" in row:
        clean(row["administrative_reason"], prose=True)
        check(kind == "work_item" and state in ("completed", "withdrawn") and row.get("tickets"))
    if "replaces" in row:
        previous = items.get(clean(row["replaces"]), {})
        check(previous.get("kind") == kind and previous["state"] == "superseded",
              "Explicit same-kind supersession required")
    if kind == "delivery" and state == "verified":
        check(any(evidence_role(refs[i]) == "artifact" for i in ids), "Inspected artifact required")
    if kind == "acceptance":
        delivery = items.get(clean(row.get("delivery_id")), {})
        integer(row.get("delivery_revision"), 1)
        check(delivery.get("kind") == "delivery" and row["from_id"] == delivery.get("reviewer_id"),
              "Acceptance requires the designated reviewer")
    else:
        check(not row.keys() & {"delivery_id", "delivery_revision"})
    explicit = ((kind == "commitment" and state in {"confirmed", "fulfilled_reported"})
                or (kind == "acceptance" and state in {"accepted", "rejected"})
                or (kind == "decision" and state == "decided"))
    check(("attestation" in row) == explicit, "Explicit statement reference required")
    if explicit:
        key = clean(row["attestation"])
        check(key in ids and refs[key].get("actor_id") == row["from_id"]
              and evidence_role(refs[key]) == "human_report", "Statement must be attributable")


def graph(items, refs):
    validate_provenance(refs, 1)
    for ref in refs.values():
        if "actor_id" in ref:
            check(items.get(ref["actor_id"], {}).get("kind") == "stakeholder")
    replacements, aliases = {}, set()
    for row in items.values():
        validate_item(row, items, refs)
        if "alias_id" in row:
            check(row["alias_id"] not in aliases, "Conflicting person links")
            aliases.add(row["alias_id"])
        if "replaces" in row:
            check(row["replaces"] not in replacements, "Conflicting replacements")
            replacements[row["replaces"]] = row["id"]
    for key, row in items.items():
        check((row["state"] == "superseded") == (key in replacements), "Incomplete supersession")
        seen = set()
        while key in replacements:
            check(key not in seen, "Cyclic supersession")
            seen.add(key)
            key = replacements[key]
