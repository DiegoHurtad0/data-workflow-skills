"""Optional v1 contract fields and their integrity rules. No source lookups."""
from __future__ import annotations

from local_io import nonempty, timestamp

LEVELS = {"proposal", "synthetic", "real_data", "independent_evaluation", "production"}
AUTHORITIES = ("tracker", "human", "artifact", "unknown")
CHANNELS = ("tracker", "export", "local", "slack", "conversation", "unknown")


def unique(items: list, label: str) -> dict:
    if not isinstance(items, list):
        raise ValueError(label + " must be a list")
    result = {}
    for item in items:
        if not isinstance(item, dict):
            raise ValueError(label + " items must be objects")
        nonempty(item.get("id"), label + ".id")
        if item["id"] in result:
            raise ValueError(f"Duplicate {label} ID: {item['id']}")
        result[item["id"]] = item
    return result


def check_version(version, current: int, field: str) -> None:
    if type(version) is not int or not 1 <= version <= current:
        raise ValueError(f"{field} must be an integer between 1 and the current contract version ({current})")


def strings(values, label):
    if not isinstance(values, list):
        raise ValueError(label + " must be a list")
    for value in values:
        nonempty(value, label)


def boolean(record, field):
    if field in record and type(record[field]) is not bool:
        raise ValueError(field + " must be a boolean")


def validate_origin(item):
    if item.get("source_authority", "unknown") not in AUTHORITIES:
        raise ValueError("Invalid source_authority")
    if item.get("acquisition_channel", "unknown") not in CHANNELS:
        raise ValueError("Invalid acquisition_channel")


def evidence_role(item):
    """Limit what inspection establishes. Never infer authority from a URL."""
    authority = item.get("source_authority", "unknown")
    channel = item.get("acquisition_channel", "unknown")
    if authority == "human":
        return "human_report"
    if item.get("verification") == "reported":
        return "reported"
    if not any(k in item for k in ("source_authority", "acquisition_channel", "legacy_ref_id")):
        return "legacy"
    if channel == "unknown" or item.get("verification") != "inspected":
        return "unknown"
    if authority == "tracker":
        return "historical_event"
    return "artifact" if authority == "artifact" else "unknown"


def official_origin(item):
    return (item.get("source_authority") == "tracker"
            and item.get("acquisition_channel") in ("tracker", "export")
            and item.get("verification") == "inspected")


def validate_snapshot(snapshot, identity):
    if not isinstance(snapshot, dict):
        raise ValueError("tracker_snapshot must be an object")
    validate_origin(snapshot)
    if any(k in snapshot for k in ("source_authority", "acquisition_channel", "verification")):
        if not official_origin(snapshot):
            raise ValueError("Only an inspected tracker snapshot or export belongs in tracker_snapshot")
    for field in ("system", "workspace", "issue_id"):
        if field in snapshot and snapshot[field] != identity[field]:
            raise ValueError("Snapshot belongs to another issue")
    for field in ("source_ref", "status_id", "status_name", "contract_ref", "project_ref"):
        if field in snapshot:
            nonempty(snapshot[field], "tracker_snapshot." + field)
    strings(snapshot.get("relation_refs", []), "relation_refs")
    boolean(snapshot, "is_closed")
    if "observed_at" in snapshot:
        observed = timestamp(snapshot["observed_at"])
        if "updated_at" in snapshot and timestamp(snapshot["updated_at"]) > observed:
            raise ValueError("Tracker update follows its observation")
    elif "updated_at" in snapshot:
        timestamp(snapshot["updated_at"])


def sourced(snapshot):
    return bool(snapshot and snapshot.get("source_ref") and snapshot.get("observed_at"))


def preserve_snapshot(previous, updated):
    old, new = previous.get("tracker_snapshot"), updated.get("tracker_snapshot")
    if old == new:
        return
    validate_snapshot(new, updated["identity"])
    if not sourced(new):
        raise ValueError("A new tracker observation needs source_ref and observed_at")
    if old:
        if old.get("observed_at") and timestamp(new["observed_at"]) <= timestamp(old["observed_at"]):
            raise ValueError("A changed snapshot needs a later observation")
        if old.get("updated_at") and (not new.get("updated_at") or
                                      timestamp(new["updated_at"]) < timestamp(old["updated_at"])):
            raise ValueError("Tracker update time would move backwards or disappear")
        updated.setdefault("tracker_history", []).append(old)


def validate_terms(state, criteria):
    contract = state["contract"]
    for field in ("acceptance_required", "outcome_required"):
        boolean(contract, field)
    if "source_kind" in contract:
        allowed = {"agreement"} if contract["status"] == "agreed" else {"proposal", "inference"}
        if contract["source_kind"] not in allowed:
            raise ValueError("Contract source_kind conflicts with its status")
    proposal = state.get("proposed_contract")
    if proposal is not None:
        if not isinstance(proposal, dict) or proposal.get("status", "proposed") != "proposed":
            raise ValueError("proposed_contract is only a proposal")
        nonempty(proposal.get("source"), "proposal source")
        if contract["status"] == "agreed" and proposal["source"] == contract["source"]:
            raise ValueError("Keep proposal and agreement sources distinct")
        if "criteria" in proposal:
            unique(proposal["criteria"], "proposed criteria")
    for field in ("science_refs", "risks", "open_questions"):
        strings(contract.get(field, []), "contract." + field)
    strings(state.get("inferences", []), "inferences")
    for field in ("dependencies", "blockers"):
        items = state.get(field, [])
        if not isinstance(items, list):
            raise ValueError(field + " must be a list")
        for item in items:
            if isinstance(item, str):
                nonempty(item, field)
                continue
            if not isinstance(item, dict):
                raise ValueError("Invalid " + field)
            if field == "blockers":
                nonempty(item.get("summary"), "blocker summary")
                boolean(item, "blocks_closure")
                ids = item.get("criterion_ids", [])
                strings(ids, "blocked criterion IDs")
                if any(key not in criteria for key in ids):
                    raise ValueError("Blocker refers to unknown criterion")
    action = state.get("next_action", {})
    if not isinstance(action, dict) or any(not isinstance(action.get(k, ""), str)
                                           for k in ("action", "owner", "expected_result")):
        raise ValueError("Invalid next_action")
    deliverables = contract.get("deliverables", [])
    if not isinstance(deliverables, list):
        raise ValueError("deliverables must be a list")
    # Old free-text entries have no stable ID. Preserve them as unassessed.
    for item in deliverables:
        if isinstance(item, str):
            nonempty(item, "legacy deliverable")
    outputs = unique([d for d in deliverables if not isinstance(d, str)], "deliverables")
    done = unique(contract.get("definition_of_done", []), "definition_of_done")
    for item in [*outputs.values(), *done.values(), *criteria.values()]:
        nonempty(item.get("text"), "requirement text")
        if "required_level" in item and item["required_level"] not in LEVELS - {"proposal"}:
            raise ValueError("Invalid required_level")
    for item in outputs.values():
        boolean(item, "required")
    return outputs, done


def validate_provenance(evidence, version):
    for item in evidence.values():
        validate_origin(item)
        if "contract_version" in item:
            check_version(item["contract_version"], version, "evidence.contract_version")
        if "verification" in item and item["verification"] not in {"reported", "inspected", "unknown"}:
            raise ValueError("Invalid evidence verification")
        if "producer" in item:
            nonempty(item["producer"], "evidence.producer")
        boolean(item, "retrievable")
        boolean(item, "applicable")
        observed = timestamp(item["observed_at"])
        if "occurred_at" in item and timestamp(item["occurred_at"]) > observed:
            raise ValueError("Evidence occurrence follows observation")
        if "supersedes" in item:
            prior = item["supersedes"]
            nonempty(prior, "supersedes")
            if prior not in evidence:
                raise ValueError("Evidence supersedes an unknown ID")
            if timestamp(evidence[prior]["observed_at"]) > observed:
                raise ValueError("A correction cannot precede its source observation")
    checked = set()
    for key in evidence:
        chain = set()
        while key and key not in checked:
            if key in chain:
                raise ValueError("Cyclic evidence supersession")
            chain.add(key)
            key = evidence[key].get("supersedes")
        checked.update(chain)


def validate_checks(checks, label, requirements, version, evidence, allow_legacy):
    if not isinstance(checks, dict):
        raise ValueError(label + " must be an object")
    for key, check in checks.items():
        if not isinstance(check, dict):
            raise ValueError("Invalid " + label + " entry")
        if not allow_legacy:
            check_version(check.get("contract_version"), version, label + ".contract_version")
            if check["contract_version"] == version and key not in requirements:
                raise ValueError(label + " refers to an unknown current requirement")
        if check.get("status") not in {"pending", "met", "not_met", "not_applicable"}:
            raise ValueError("Invalid " + label + " status")
        ids = check.get("evidence_ids", [])
        strings(ids, label + " evidence_ids")
        if any(key not in evidence for key in ids):
            raise ValueError(label + " refers to unknown evidence")


def validate_context(state, evidence, version):
    if "record_id" in state:
        nonempty(state["record_id"], "record_id")
    refs = unique(state.get("legacy_refs", []), "legacy_refs")
    for ref in refs.values():
        if set(ref) - {"id", "source_ref", "format", "revision"}:
            raise ValueError("Keep legacy_refs limited to pointers and revisions")
        for name in ("source_ref", "format"):
            nonempty(ref.get(name), "legacy_refs." + name)
        if "revision" in ref:
            nonempty(ref["revision"], "legacy_refs.revision")
    for item in evidence.values():
        if "legacy_ref_id" in item:
            nonempty(item["legacy_ref_id"], "legacy_ref_id")
            if item["legacy_ref_id"] not in refs:
                raise ValueError("Evidence references an unknown legacy record")
    # An untyped v1 snapshot cannot promote an explicitly indirect source.
    indirect = {item["source_ref"] for item in evidence.values()
                if not official_origin(item) and evidence_role(item) != "legacy"}
    indirect.update(ref["source_ref"] for ref in refs.values())
    history = state.get("tracker_history", [])
    if not isinstance(history, list):
        raise ValueError("tracker_history must be a list")
    previous = None
    for snapshot in [*history, state.get("tracker_snapshot")]:
        if snapshot is None and not history:
            continue
        validate_snapshot(snapshot, state["identity"])
        if snapshot.get("source_ref") in indirect:
            raise ValueError("Indirect evidence cannot supply an official snapshot")
        if previous and (not snapshot.get("observed_at") or timestamp(snapshot["observed_at"]) <= previous):
            raise ValueError("Tracker observations must advance")
        if snapshot.get("observed_at"):
            previous = timestamp(snapshot["observed_at"])
    if "outcome_contract_version" in state:
        check_version(state["outcome_contract_version"], version, "outcome_contract_version")
    for decision in unique(state.get("decisions"), "decisions").values():
        if "contract_version" in decision:
            check_version(decision["contract_version"], version, "decision.contract_version")
            nonempty(decision.get("summary"), "decision summary")
            nonempty(decision.get("source_ref"), "decision source_ref")
        ids = decision.get("evidence_ids", [])
        strings(ids, "decision evidence_ids")
        if any(key not in evidence for key in ids):
            raise ValueError("Decision refers to unknown evidence")
        if decision.get("kind") in {"accepted", "not_required", "rejected", "pending", "reopen_review"}:
            check_version(decision.get("contract_version"), version, "decision.contract_version")
        if decision.get("kind") == "reopen_review":
            nonempty(decision.get("snapshot_ref"), "reopening source")
            timestamp(decision.get("snapshot_observed_at"))
            if not any(s and s.get("source_ref") == decision["snapshot_ref"]
                       and s.get("observed_at") == decision["snapshot_observed_at"]
                       and s.get("is_closed") is False for s in [*history, state.get("tracker_snapshot")]):
                raise ValueError("Review references an unknown opening observation")
