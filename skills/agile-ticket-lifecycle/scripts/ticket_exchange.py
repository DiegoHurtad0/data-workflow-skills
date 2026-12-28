"""Optional v1 exchange fields, observation limits and source conflicts."""
from __future__ import annotations

from copy import deepcopy
import re

from local_io import nonempty, timestamp
from ticket_contract import evidence_role, official_origin, strings, unique

SNAPSHOT_FIELDS = ("system", "workspace", "issue_id", "key", "team_id", "project_ref", "assignee_ref",
                   "parent_ref", "status_id", "status", "status_name", "priority", "is_closed",
                   "created_at", "started_at", "completed_at", "updated_at", "source_revision",
                   "extracted_at", "history_coverage", "limitations", "relation_refs", "contract_ref",
                   "comment_count")
META = {"source_authority", "source_transport", "acquisition_channel", "source_ref", "observed_at",
        "verification", "snapshot_version", "availability"}
OPTIONAL = {"inferences", "proposed_contract", "tracker_history", "legacy_refs", "outcome_contract_version",
            "extensions", "person_aliases", "work_evidence_ids", "operational_start", "discrepancies"}


def available(item, cutoff, *, observation_required=True):
    observed = timestamp(item.get("observed_at")) if observation_required or "observed_at" in item else None
    if observed and observed > cutoff:
        raise ValueError("Observation after validation cutoff")
    if "extracted_at" in item:
        extracted = timestamp(item["extracted_at"])
        if extracted > cutoff or (observed and observed > extracted):
            raise ValueError("Extraction must be between observation and cutoff")
    return observed


def field_states(snapshot):
    return {key: "observed" if key in snapshot else snapshot.get("availability", {}).get(key, "missing")
            for key in SNAPSHOT_FIELDS}


def check_snapshot(item, previous, cutoff):
    observed = available(item, cutoff, observation_required=False)
    if item.get("source_transport") == "slack":
        raise ValueError("A Slack notice is historical evidence only")
    if previous and previous.get("snapshot_version") == 1 and "snapshot_version" not in item:
        raise ValueError("Cannot downgrade a versioned snapshot")
    if "snapshot_version" not in item:
        return
    if type(item["snapshot_version"]) is not int or item["snapshot_version"] != 1:
        raise ValueError("Unknown snapshot_version")
    if not official_origin(item) or not observed or not item.get("source_ref"):
        raise ValueError("Official observation requires inspected tracker provenance")
    if set(item) - META - set(SNAPSHOT_FIELDS):
        raise ValueError("Unknown official snapshot field")
    if item.get("source_transport") not in ("mcp", "api", "export"):
        raise ValueError("Missing official source transport")
    unavailable = item.get("availability", {})
    if not isinstance(unavailable, dict) or any(
            k in item or k not in SNAPSHOT_FIELDS or v not in ("unknown", "unavailable", "not_applicable")
            for k, v in unavailable.items()):
        raise ValueError("Conflicting snapshot field availability")
    for key in SNAPSHOT_FIELDS:
        if key not in item:
            continue
        value = item[key]
        if key in ("priority", "comment_count"):
            if type(value) is not int or value < 0:
                raise ValueError("Invalid " + key)
        elif key in ("relation_refs", "limitations"):
            strings(value, key)
        elif key.endswith("_at"):
            if key != "extracted_at" and timestamp(value) > observed:
                raise ValueError("Tracker timestamp after observation")
        elif key != "is_closed":
            nonempty(value, key)
    if item.get("history_coverage") not in (None, "unavailable", "partial", "complete"):
        raise ValueError("Unknown history coverage")
    if item["source_transport"] == "mcp" and item.get("history_coverage") == "complete":
        raise ValueError("A connector snapshot does not prove complete history")
    if "created_at" in item and any(timestamp(item[k]) < timestamp(item["created_at"])
                                    for k in ("started_at", "completed_at", "updated_at") if k in item):
        raise ValueError("Tracker event before creation")
    if previous:
        if previous.get("created_at") and item.get("created_at", previous["created_at"]) != previous["created_at"]:
            raise ValueError("Conflicting tracker creation timestamps")
        same_revision = previous.get("source_revision") and previous["source_revision"] == item.get("source_revision")
        same_time = (previous.get("updated_at") and previous.get("updated_at") == item.get("updated_at")
                     and not (previous.get("source_revision") and item.get("source_revision")))
        if same_revision or same_time:
            for k in set(SNAPSHOT_FIELDS) - {"extracted_at", "history_coverage", "limitations"}:
                if k in previous and k in item and previous[k] != item[k]:
                    raise ValueError("Conflicting observations at one source revision: " + k)


def validate_exchange(state, cutoff):
    prior = None
    for snap in [*state.get("tracker_history", []), state.get("tracker_snapshot")]:
        if snap is not None:
            check_snapshot(snap, prior, cutoff)
            prior = snap
    ext = state.get("extensions", {})
    if not isinstance(ext, dict) or any(not re.fullmatch(r"[a-z][a-z0-9_-]*(\.[a-z][a-z0-9_-]*)+", key)
                                          or not isinstance(value, dict) for key, value in ext.items()):
        raise ValueError("Extensions require namespaced objects")
    for item in state["evidence"]:
        available(item, cutoff)
    for item in state["events"]:
        available(item, cutoff)
        if item["kind"] != "scheduled" and timestamp(item["occurred_at"]) > cutoff:
            raise ValueError("Future event requires scheduled kind")
    for decision in state["decisions"]:
        available(decision, cutoff, observation_required=False)
    seen = set()
    for link in unique(state.get("person_aliases", []), "person_aliases").values():
        available(link, cutoff)
        nonempty(link.get("source_ref"), "identity confirmation")
        ids = link.get("identities")
        if link.get("confirmed") is not True or not isinstance(ids, list) or len(ids) < 2:
            raise ValueError("Person links require confirmed identities")
        for profile in ids:
            if not isinstance(profile, dict):
                raise ValueError("Invalid identity")
            key = tuple(profile.get(k) for k in ("system", "workspace", "user_id"))
            for part in key:
                nonempty(part, "stable account identity")
            if key in seen:
                raise ValueError("Conflicting person links")
            seen.add(key)
    work = state.get("work_evidence_ids", [])
    strings(work, "work_evidence_ids")
    known = {item["id"] for item in state["evidence"] if "occurred_at" in item}
    if set(work) - known:
        raise ValueError("Work reference needs dated evidence")
    if "operational_start" in state:
        start = state["operational_start"]
        if not isinstance(start, dict) or start.get("quality") != "confirmed":
            raise ValueError("Operational start needs explicit confirmation")
        nonempty(start.get("source_ref"), "operational start source")
        if timestamp(start.get("at")) > available(start, cutoff):
            raise ValueError("Confirmed work start follows observation")
    conflicts = {}
    for row in unique(state.get("discrepancies", []), "discrepancies").values():
        if "resolves" in row:
            nonempty(row.get("resolution"), "resolution")
            nonempty(row.get("source_ref"), "resolution source")
            target = row["resolves"]
            if target not in conflicts or available(row, cutoff) < conflicts.pop(target):
                raise ValueError("Invalid discrepancy resolution")
            continue
        nonempty(row.get("field"), "disputed field")
        obs = row.get("observations")
        if not isinstance(obs, list) or any(not isinstance(o, dict) for o in obs):
            raise ValueError("Discrepancy needs observations")
        for o in obs:
            if o.get("source") not in ("official", "reported", "local") or "value" not in o:
                raise ValueError("Missing discrepancy source or value")
            nonempty(o.get("source_ref"), "observation source")
        if len({o["source"] for o in obs}) < 2 or all(o["value"] == obs[0]["value"] for o in obs):
            raise ValueError("Discrepancy needs conflicting sources")
        conflicts[row["id"]] = max(available(o, cutoff) for o in obs)


def starts(state):
    snap = state.get("tracker_snapshot") or {}
    if not (snap.get("observed_at") and snap.get("source_ref")):
        snap = {}
    replaced = {e.get("supersedes") for e in state["evidence"]}
    rows = [e for e in state["evidence"] if e["id"] in state.get("work_evidence_ids", [])
            and e["id"] not in replaced and e.get("applicable", True) and e.get("retrievable", True)
            and e["level"] != "proposal"
            and evidence_role(e) in ("artifact", "legacy") and e.get("verification") == "inspected"]
    first = min(rows, key=lambda e: timestamp(e["occurred_at"])) if rows else None
    return dict(tracker_creation=snap.get("created_at"), tracker_start=snap.get("started_at"),
                first_evidenced_work=dict(at=first["occurred_at"], evidence_id=first["id"],
                                          quality=first["verification"]) if first else None,
                operational_start=deepcopy(state.get("operational_start")))
