"""Pure projections of a validated v1 ticket. No clock, I/O or tracker effects."""
from __future__ import annotations

from copy import deepcopy
from ticket_contract import evidence_role, sourced


def evidence_gaps(item, version, superseded, level=None):
    """Keep missing provenance distinct from explicit contrary evidence."""
    problems, missing = [], []
    role = evidence_role(item)
    if role not in ("legacy", "artifact"):
        problems.append("insufficient evidence of delivery (" + role + ")")
    if item["id"] in superseded:
        problems.append("superseded")
    if item["level"] == "proposal" or (level and level != item["level"]):
        problems.append("level does not support this requirement")
    expected = {"contract_version": version, "verification": "inspected",
                "applicable": True, "retrievable": True}
    for field, value in expected.items():
        if field not in item or item[field] == "unknown":
            missing.append(field)
        elif item[field] != value:
            problems.append(f"{field}={item[field]}")
    for field in ("producer", "occurred_at"):
        if field not in item:
            missing.append(field)
    return problems, missing


def evaluate(item, check, version, evidence, superseded):
    """Return progress category, explanation and legacy structural result."""
    if not check or check["contract_version"] != version:
        return "unknown", "no check for the current contract version", False
    if check["status"] == "not_applicable":
        if all(isinstance(check.get(k), str) and check[k].strip() for k in ("reason", "source_ref")):
            return "excepted", check["reason"] + " @ " + check["source_ref"], True
        return "unknown", "exception needs a reason and agreement source", False
    if check["status"] != "met":
        return "pending", check["status"], False
    ids = check.get("evidence_ids", [])
    if not ids:
        return "insufficient_evidence", "no evidence", False
    gaps, structural = [], True
    for key in ids:
        problems, missing = evidence_gaps(evidence[key], version, superseded, item.get("required_level"))
        if problems:
            structural = False
        if missing:
            problems.append("unknown " + ", ".join(missing))
        if problems:
            gaps.append(key + " " + ", ".join(problems))
    if gaps:
        return "insufficient_evidence", " / ".join(gaps), structural
    return "satisfied", "inspected " + ", ".join(ids), True


def acceptance_check(state, decision_version, evidence, superseded):
    contract = state["contract"]
    version = contract["version"]
    status = state["acceptance"]
    if status in {"pending", "rejected"}:
        return "pending", "Acceptance is " + status, False
    if status == "unknown":
        return "unknown", "Acceptance requirement is unknown", False
    if decision_version != version:
        return "unknown", "Acceptance or waiver needs a decision for this contract version", False
    source = state.get("acceptance_source")
    if status == "accepted" and not (isinstance(source, str) and source.strip()):
        return "unknown", "Acceptance lacks its source", False
    if status == "not_required" and contract.get("acceptance_required"):
        return "pending", "Acceptance is required by this agreement", False
    decisions = [d for d in state["decisions"] if d.get("kind") in
                 {"accepted", "not_required", "pending", "rejected"} and d.get("contract_version") == version]
    if decisions:
        latest = decisions[-1]
        if latest["kind"] != status or latest["source_ref"] != source:
            return "pending", "Acceptance conflicts with the latest decision for this version", False
        if any(d.get("kind") in {"accepted", "not_required"} and d.get("source_ref") == source
               and d.get("contract_version") != version for d in state["decisions"]):
            return "pending", "Acceptance source reused across versions", False
        for key in latest.get("evidence_ids", []):
            if any(evidence_gaps(evidence[key], version, superseded)):
                return "unknown", "Acceptance relies on insufficient evidence " + key, False
        return "satisfied", status + " @ " + source, True
    if status == "not_required" and contract.get("acceptance_required") is False:
        return "satisfied", "Waived by agreement @ " + contract["source"], True
    return "unknown", "Acceptance needs a sourced decision in the current decision log", True


def official_view(state):
    snapshot = state.get("tracker_snapshot")
    if not sourced(snapshot):
        return {"observed": False, "status": None, "is_closed": None, "freshness": "unknown"}
    result = deepcopy(snapshot)
    result.update(observed=True, freshness="unknown")
    result.setdefault("is_closed", None)
    result.setdefault("status", result.get("status_name"))
    return result


def pending_reopening(state, version):
    """A later open observation cannot erase a prior closure or imply new scope."""
    closed = None
    reopened = None
    for snapshot in [*state.get("tracker_history", []), state.get("tracker_snapshot")]:
        if not sourced(snapshot) or "is_closed" not in snapshot:
            continue
        if snapshot["is_closed"]:
            reopened = None
        elif closed:
            reopened = snapshot
        closed = snapshot["is_closed"]
    return reopened is not None and not any(
        d.get("kind") == "reopen_review" and d.get("contract_version") == version
        and d.get("snapshot_ref") == reopened["source_ref"]
        and d.get("snapshot_observed_at") == reopened["observed_at"] for d in state["decisions"])


def assess(state, decision_version):
    contract = state["contract"]
    version = contract["version"]
    evidence = {e["id"]: e for e in state["evidence"]}
    superseded = {e.get("supersedes") for e in evidence.values()}
    conditions, reasons = [], []

    def record(name, status, detail, structural=None):
        conditions.append(dict(condition=name, status=status, detail=detail))
        if structural is False or (structural is None and status != "satisfied"):
            reasons.append(name + ": " + detail)

    agreed = contract["status"] == "agreed"
    record("contract", "satisfied" if agreed else "pending",
           contract["source"] if agreed else "Scope and criteria are still proposed")
    if not contract["criteria"]:
        record("criteria", "unknown", "No acceptance criteria recorded")
    if len(state["contract_history"]) != version - 1:
        record("history", "unknown", "Incomplete prior contract sequence", True)
    if agreed and contract.get("source_kind") == "agreement" and any(
        prior.get("source") == contract["source"] for prior in state["contract_history"]
    ):
        record("agreement_source", "unknown", "Identify the distinct agreement revision for this scope")
    blockers = [b for b in state.get("blockers", []) if isinstance(b, str) or b.get("blocks_closure", True)]
    blocked = {key for b in blockers if isinstance(b, dict) for key in b.get("criterion_ids", [])}
    if "blockers" in state:
        record("blockers", "pending" if blockers else "satisfied",
               ", ".join(b if isinstance(b, str) else b["summary"] for b in blockers) or "None recorded for closure")
    else:
        record("blockers", "unknown", "No blocker assessment available", True)

    groups = ("satisfied", "excepted", "pending", "blocked", "insufficient_evidence", "unknown")
    progress = dict(contract_version=version, scope=contract.get("scope") if agreed else None,
                    criteria={group: [] for group in groups}, pending_deliverables=[])
    criteria = {c["id"]: c for c in state["criterion_checks"]}
    for label, checks in (("criteria", criteria), ("deliverables", state.get("deliverable_checks", {})),
                          ("definition_of_done", state.get("done_checks", {}))):
        if label not in contract:
            record(label, "unknown", "Requirements not supplied", True)
        for item in contract.get(label, []):
            if isinstance(item, str):
                record(label, "unknown", "Unidentified legacy deliverable " + item)
                progress["pending_deliverables"].append(item)
                continue
            if label == "deliverables" and not item.get("required", True):
                continue
            key = item["id"]
            category, detail, structural = evaluate(item, checks.get(key), version, evidence, superseded)
            if not agreed:
                category, detail, structural = "unknown", "No agreed scope", False
            elif label == "criteria" and key in blocked:
                category, detail, structural = "blocked", "Blocked by a recorded dependency", False
            if label == "criteria":
                progress["criteria"][category].append(key)
            passed = category in ("satisfied", "excepted")
            if label == "deliverables" and not passed:
                progress["pending_deliverables"].append(key)
            status = "satisfied" if passed else ("pending" if category in ("pending", "blocked") else "unknown")
            record(label + "." + key, status, detail, structural)

    if contract.get("outcome_required"):
        if state["outcome"] == "not_evaluated":
            record("outcome", "pending", "The agreement requires an evaluated outcome")
        elif state.get("outcome_contract_version") != version:
            record("outcome", "unknown", "Outcome is not scoped to this version",
                   "outcome_contract_version" not in state)
        else:
            record("outcome", "satisfied", state["outcome"])

    work = state["work_status"]
    completed = work == "completed"
    review = work in {"completed", "in_review"} and all(c["status"] == "satisfied" for c in conditions)
    record("work", "satisfied" if completed else "pending", work)
    record("acceptance", *acceptance_check(state, decision_version, evidence, superseded))
    official = official_view(state)
    discrepancies = []
    if pending_reopening(state, version):
        discrepancies.append("Reopened after recorded closure. Reconcile scope and evidence.")
        record("reopening", "pending", discrepancies[-1])
    ready = all(c["status"] == "satisfied" for c in conditions)
    if official["is_closed"] and not ready:
        discrepancies.append("Observed official closure with unresolved local conditions.")
    return dict(
        revision=state["revision"], record_id=state.get("record_id"), identity=deepcopy(state["identity"]),
        contract_version=version, acceptance_contract_version=decision_version,
        official=official, officially_closed=official["is_closed"], discrepancies=discrepancies,
        work_status=work, work_completed=completed, has_closure_blockers=bool(blockers) if "blockers" in state else None,
        evidence_level=state["evidence_level"],
        outcome=state["outcome"], acceptance=state["acceptance"], technical_progress=progress,
        ready_for_review=review, awaiting_acceptance=review and state["acceptance"] == "pending",
        ready_for_closure=ready, conditions=conditions, mechanical_readiness=not reasons, reasons=reasons,
        limitation="Local recommendation only. Mechanical readiness is a legacy minimum. "
                   "No verification of authenticity, scientific quality, live freshness or authorization.")
