"""Create, validate and revision-commit evidence-backed local ticket records.

No network calls, remote transitions, scheduling, or inferred completion.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys
from uuid import uuid4
import operation_log

from local_io import atomic_json, atomic_text, locked, nonempty, now_iso, read_json, timestamp
from ticket_assessment import assess
from ticket_exchange import OPTIONAL, field_states, starts, validate_exchange
from ticket_contract import (LEVELS, check_version, evidence_role, preserve_snapshot, unique, validate_checks,
                             validate_context, validate_provenance, validate_terms)

WORK = {"not_started", "in_progress", "in_review", "completed", "cancelled"}
OUTCOMES = {"not_evaluated", "favorable", "unfavorable", "inconclusive"}
ACCEPTANCE = {"unknown", "not_required", "pending", "accepted", "rejected"}
APPEND_ONLY = ("evidence", "events", "decisions")


def same_json(left, right):
    """Distinguish booleans from numeric values during history comparisons."""
    return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)


def acceptance_version(state: dict) -> int | None:
    """Legacy v1 decisions can be unambiguous only on the first agreement."""
    version = state.get("acceptance_contract_version")
    if version is not None:
        return version
    history = state["contract_history"]
    current = state["contract"]["version"]
    if any(item.get("status") != "proposed" for item in history):
        return None
    # An initial, uncommitted candidate can be one revision ahead of its history.
    if current == len(history) + 1 or (not history and state["revision"] == 0 and current == 2):
        return current
    return None


def validate(state: dict, *, as_of=None) -> None:
    _validate(state, allow_legacy_checks=False, as_of=as_of)


def _validate(state: dict, *, allow_legacy_checks: bool, as_of=None) -> None:
    if type(state.get("schema_version")) is not int or state["schema_version"] != 1:
        raise ValueError("Unsupported schema_version")
    if type(state.get("revision")) is not int or state["revision"] < 0:
        raise ValueError("revision must be a nonnegative integer")
    for key in ("system", "workspace", "issue_id", "key"):
        nonempty(state.get("identity", {}).get(key), "identity." + key)
    timestamp(state["created_at"])
    timestamp(state["updated_at"])
    for field, values in (("work_status", WORK), ("evidence_level", LEVELS),
                          ("outcome", OUTCOMES), ("acceptance", ACCEPTANCE)):
        if state.get(field) not in values:
            raise ValueError(f"Invalid {field}: {state.get(field)!r}")
    contract = state["contract"]
    if type(contract.get("version")) is not int or contract["version"] < 1:
        raise ValueError("contract.version must be a positive integer")
    if contract.get("status") not in {"proposed", "agreed"}:
        raise ValueError("contract.status must be proposed or agreed")
    if contract["status"] == "agreed":
        for field in ("source", "problem", "goal", "scope"):
            nonempty(contract.get(field), "agreed contract." + field)
    if not isinstance(state.get("aliases"), list):
        raise ValueError("aliases must be a list")
    if not isinstance(state.get("contract_history"), list) or any(
        not isinstance(item, dict) for item in state["contract_history"]
    ):
        raise ValueError("contract_history must be a list of contracts")
    if state.get("acceptance_contract_version") is not None:
        check_version(state["acceptance_contract_version"], contract["version"], "acceptance_contract_version")
    version = contract["version"]
    for offset, archived in enumerate(reversed(state["contract_history"]), 1):
        check_version(archived.get("version"), version, "history version")
        if archived["version"] != version - offset or archived.get("status") not in {"proposed", "agreed"}:
            raise ValueError("Invalid contract history sequence")
    criteria = unique(contract.get("criteria"), "criteria")
    outputs, done = validate_terms(state, criteria)
    for criterion in criteria.values():
        nonempty(criterion.get("text"), "criterion.text")
        nonempty(criterion.get("verification"), "criterion.verification")
    evidence = unique(state.get("evidence"), "evidence")
    for item in evidence.values():
        for field in ("source_ref", "summary", "artifact_version"):
            nonempty(item.get(field), "evidence." + field)
        timestamp(item["observed_at"])
        if item.get("level") not in LEVELS:
            raise ValueError("Evidence requires an explicit level")
    validate_provenance(evidence, version)
    validate_context(state, evidence, version)
    superseded = {item.get("supersedes") for item in evidence.values()}
    if state["evidence_level"] != "proposal" and not any(
        e["level"] == state["evidence_level"] and e["id"] not in superseded for e in evidence.values()
    ):
        raise ValueError("Recorded evidence level requires current evidence at that level")
    checks = unique(state.get("criterion_checks"), "criterion_checks")
    validate_checks(checks, "criterion_checks", criteria, version, evidence, allow_legacy_checks)
    for check in checks.values():
        ids = check.get("evidence_ids", [])
        if check["status"] == "met" and (not ids or any(e in superseded for e in ids)):
            raise ValueError("A met criterion needs current, nonsuperseded evidence")
        if check["status"] == "not_applicable":
            nonempty(check.get("reason"), "not_applicable reason")
            nonempty(check.get("source_ref"), "not_applicable agreement source")
    for field, requirements in (("done_checks", done), ("deliverable_checks", outputs)):
        validate_checks(state.get(field, {}), field, requirements, version, evidence, allow_legacy_checks)
    events = unique(state.get("events"), "events")
    source_events = set()
    for event in events.values():
        for field in ("source_id", "source_event_id", "summary", "kind"):
            nonempty(event.get(field), "event." + field)
        timestamp(event["occurred_at"])
        timestamp(event["observed_at"])
        pair = (event["source_id"], event["source_event_id"])
        if pair in source_events:
            raise ValueError("Repeated source event; merge observations before committing")
        source_events.add(pair)
        ids = event.get("evidence_ids", [])
        if not isinstance(ids, list) or any(e not in evidence for e in ids):
            raise ValueError("Event refers to unknown evidence")
        if event["kind"] == "progress" and not ids:
            raise ValueError("Progress event requires evidence; use observation for unverified notes")
    unique(state.get("checklist", []), "checklist")
    cutoff = timestamp(now_iso() if as_of is None else as_of)
    validate_exchange(state, cutoff)
    operation_log.summary(state.get("pending_remote_changes", []), cutoff=cutoff, identity=state["identity"])


def unknown_fields(state):
    return sorted(set(state) - KNOWN_FIELDS)


def readiness(state: dict, *, as_of=None) -> dict:
    """Explain local review and closure separately from the last official observation."""
    validate(state, as_of=as_of)
    version = state.get("acceptance_contract_version")
    if state["acceptance"] in {"accepted", "not_required"}:
        version = acceptance_version(state)
    result = assess(state, version)
    result["unknown_fields"] = unknown_fields(state)
    if result["official"].get("snapshot_version") == 1:
        result["official"]["field_states"] = field_states(state["tracker_snapshot"])
    return result


def handoff(state: dict, *, as_of=None) -> dict:
    """Recover the live contract and source pointers from one local revision."""
    result = readiness(state, as_of=as_of)
    result["operation_summary"] = operation_log.summary(state.get("pending_remote_changes", []),
                                                        cutoff=timestamp(as_of or now_iso()))
    result.update(starts=starts(state), source_discrepancies=deepcopy(state.get("discrepancies", [])),
                  person_aliases=deepcopy(state.get("person_aliases", [])),
                  extensions=deepcopy(state.get("extensions", {})))
    for name in ("contract", "proposed_contract", "inferences", "dependencies", "blockers",
                 "next_action", "decisions", "pending_remote_changes", "aliases", "acceptance_source",
                 "outcome_contract_version", "criterion_checks", "deliverable_checks", "done_checks"):
        result[name] = deepcopy(state.get(name))
    result["evidence"] = [{key: item[key] for key in (
        "id", "summary", "source_ref", "producer", "artifact_version", "level", "occurred_at",
        "observed_at", "extracted_at", "contract_version", "verification", "applicable", "retrievable", "supersedes",
        "source_authority", "acquisition_channel", "legacy_ref_id"
    ) if key in item} for item in state["evidence"]]
    result["evidence_roles"] = {e["id"]: evidence_role(e) for e in state["evidence"]}
    result["events"] = [{key: deepcopy(event[key]) for key in (
        "id", "source_id", "source_event_id", "kind", "summary", "occurred_at", "observed_at",
        "verification", "evidence_ids"
    ) if key in event} for event in state["events"]]
    result["legacy_refs"] = deepcopy(state.get("legacy_refs", []))
    return result


def initial(system: str, workspace: str, issue_id: str, key: str, at: str) -> dict:
    return {"schema_version": 1, "revision": 0, "record_id": str(uuid4()),
            "identity": {"system": system, "workspace": workspace, "issue_id": issue_id, "key": key},
            "aliases": [], "created_at": at, "updated_at": at,
            "contract": {"version": 1, "status": "proposed", "source": None,
                         "problem": "", "goal": "", "scope": "", "out_of_scope": "",
                         "deliverables": [], "criteria": [], "definition_of_done": []},
            "contract_history": [], "work_status": "not_started", "evidence_level": "proposal",
            "outcome": "not_evaluated", "acceptance": "unknown", "acceptance_source": None,
            "acceptance_contract_version": None,
            "tracker_snapshot": None, "criterion_checks": [], "done_checks": {}, "deliverable_checks": {},
            "checklist": [],
            "evidence": [], "events": [], "decisions": [], "blockers": [], "dependencies": [],
            "next_action": {"action": "Define the ticket contract", "owner": "", "expected_result": ""},
            "pending_remote_changes": []}


KNOWN_FIELDS = OPTIONAL | set("""
    schema_version revision record_id identity aliases created_at updated_at contract contract_history
    work_status evidence_level outcome acceptance acceptance_source acceptance_contract_version
    tracker_snapshot criterion_checks done_checks deliverable_checks checklist evidence events decisions
    blockers dependencies next_action pending_remote_changes
""".split())


def initialize(directory: Path, system: str, workspace: str, issue_id: str, key: str) -> dict:
    directory.mkdir(parents=True, exist_ok=True)
    with locked(directory / ".state.lock"):
        path = directory / "state.json"
        if path.exists():
            raise ValueError("Ticket already exists; read it and use update with its revision")
        state = initial(system, workspace, issue_id, key, now_iso())
        validate(state)
        assets = Path(__file__).resolve().parent.parent / "assets"
        for template, target in (("ticket-contract.md", "ticket.md"), ("handoff.md", "handoff.md")):
            if not (directory / target).exists() and (assets / template).exists():
                atomic_text(directory / target, (assets / template).read_text(encoding="utf-8"))
        atomic_json(path, state)
    return state


def commit(directory: Path, candidate: dict, expected_revision: int, *, as_of=None) -> dict:
    with locked(directory / ".state.lock"):
        path = directory / "state.json"
        previous = read_json(path)
        # Old v1 writers allowed these lists to be omitted when empty. Permit an
        # explicit repair in the candidate, never persist an incomplete candidate.
        for collection in (*APPEND_ONLY, "criterion_checks"):
            previous.setdefault(collection, [])
        previous["contract"].setdefault("criteria", [])
        # A legacy check may be corrected in place under the same agreement.
        # It must never become current just because a writer advances the scope.
        clock = now_iso() if as_of is None else as_of
        _validate(previous, allow_legacy_checks=same_json(previous["contract"], candidate.get("contract")),
                  as_of=clock)
        if (type(expected_revision) is not int or type(candidate.get("revision")) is not int
                or previous["revision"] != expected_revision or candidate["revision"] != expected_revision):
            raise ValueError("Revision conflict: reread state.json and reconcile; no overwrite performed")
        updated = deepcopy(candidate)
        if unknown_fields(previous) != unknown_fields(updated) or any(
                not same_json(previous[k], updated[k]) for k in unknown_fields(previous)):
            raise ValueError("Preserve unknown fields unchanged and use namespaced extensions")
        for field in ("system", "workspace", "issue_id"):
            if updated.get("identity", {}).get(field) != previous["identity"][field]:
                raise ValueError("Stable issue identity cannot change")
        for collection in (*APPEND_ONLY, "legacy_refs", "person_aliases", "discrepancies"):
            entries = updated.get(collection, None if collection in APPEND_ONLY else [])
            unique(entries, collection)
            prior = previous.get(collection, [])
            if not same_json(entries[:len(prior)], prior):
                raise ValueError(collection + " is append-only; add a correction with a new ID")
        for field in ("created_at", "contract_history", "aliases", "record_id", "tracker_history"):
            if not same_json(updated.get(field), previous.get(field)):
                raise ValueError(field + " is managed by the store")
        preserve_snapshot(previous, updated)
        old_contract, new_contract = previous["contract"], updated["contract"]
        if not same_json(old_contract, new_contract):
            if old_contract["status"] == "agreed" and new_contract.get("status") != "agreed":
                raise ValueError("Keep the agreed contract; record suggested revisions in proposed_contract")
            if new_contract.get("version") != old_contract["version"] + 1:
                raise ValueError("Changed contract requires version + 1, including proposed-to-agreed")
            nonempty(new_contract.get("change_note"), "contract.change_note")
            proposal = previous.get("proposed_contract") or {}
            if new_contract.get("status") == "agreed" and (
                new_contract.get("source") == proposal.get("source")
                or (old_contract["status"] == "proposed" and old_contract.get("source") == new_contract.get("source"))
            ):
                raise ValueError("Agreement needs a source distinct from the proposal")
            updated["contract_history"].append(deepcopy(old_contract))
        if updated["identity"]["key"] != previous["identity"]["key"]:
            updated["aliases"].append(previous["identity"]["key"])
        updated["revision"] = expected_revision + 1
        updated["updated_at"] = clock
        validate(updated, as_of=clock)
        operation_log.validate_changes(previous.get("pending_remote_changes", []),
                                       updated.get("pending_remote_changes", []),
                                       cutoff=timestamp(clock), identity=updated["identity"])
        if new_contract["status"] == "agreed" and updated["acceptance"] in {"accepted", "not_required"}:
            version = acceptance_version(updated)
            if (updated["acceptance"] == previous["acceptance"] == "accepted"
                    and version == new_contract["version"] and version != acceptance_version(previous)
                    and updated.get("acceptance_source") == previous.get("acceptance_source")):
                raise ValueError("Renewed acceptance needs a new acceptance_source for this contract")
            updated["acceptance_contract_version"] = version
        atomic_json(path, updated)
        return updated


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("init")
    create.add_argument("--dir", required=True, type=Path)
    for name in ("system", "workspace", "issue-id", "key"):
        create.add_argument("--" + name, required=True)
    update = sub.add_parser("update")
    update.add_argument("--dir", required=True, type=Path)
    update.add_argument("--candidate", required=True, type=Path)
    update.add_argument("--expected-revision", required=True, type=int)
    for name in ("validate", "readiness", "handoff"):
        check = sub.add_parser(name)
        check.add_argument("state", type=Path)
        check.add_argument("--as-of", help="ISO observation cutoff for reproducible offline review")
    args = parser.parse_args()
    try:
        if args.command == "init":
            result = initialize(args.dir, args.system, args.workspace, args.issue_id, args.key)
        elif args.command == "update":
            if args.candidate.resolve() == (args.dir / "state.json").resolve():
                raise ValueError("Use a separate candidate file; never edit canonical state.json in place")
            result = commit(args.dir, read_json(args.candidate), args.expected_revision)
        else:
            state = read_json(args.state)
            if args.command == "validate":
                validate(state, as_of=args.as_of)
                result = {"valid": True, "revision": state["revision"], "unknown_fields": unknown_fields(state)}
            else:
                result = (handoff if args.command == "handoff" else readiness)(state, as_of=args.as_of)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, KeyError, TypeError, OSError) as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(2)


if __name__ == "__main__":
    main()
