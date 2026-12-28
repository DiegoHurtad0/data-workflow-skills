"""Read-only ticket joins and grounded opportunities. No journal or connector writes."""
from __future__ import annotations

from operation_log import digest, draft, summary
from stakeholder_model import IDENTITY, calendar_day, check, clean, instant, ticket_key
from ticket_store import readiness


def ticket_index(tickets, as_of):
    result = {}
    for record in tickets:
        assessment = readiness(record, as_of=as_of)
        key = tuple(clean(record["identity"][k]) for k in IDENTITY)
        check(key not in result, "Choose one revision per ticket")
        official = assessment["official"]
        conflicts = {d["id"] for d in record.get("discrepancies", []) if "resolves" not in d}
        conflicts -= {d["resolves"] for d in record.get("discrepancies", []) if "resolves" in d}
        journal = summary(record.get("pending_remote_changes", []), cutoff=instant(as_of),
                          identity=record["identity"])
        pending = bool(journal["legacy"]) or any(
            op["status"] not in ("cancelled", "rejected", "superseded", "confirmed")
            for op in journal["operations"].values())
        result[key] = dict(revision=record["revision"], contract_version=assessment["contract_version"],
                           title_digest=(digest(official["title"].strip().casefold())
                                         if isinstance(official.get("title"), str) else None),
                           observed_at=official.get("observed_at"), freshness="unknown",
                           status_id=clean(official["status_id"]) if official.get("status_id") else None,
                           official_due_date=(calendar_day(official["due_date"]).isoformat()
                                              if official.get("due_date") else None),
                           officially_closed=assessment["officially_closed"],
                           acceptance=assessment["acceptance"], ready_for_closure=assessment["ready_for_closure"],
                           discrepancies=sorted(clean(k) for k in conflicts), pending_operations=pending,
                           closure_conflict=bool(assessment["discrepancies"]))
    return result


def parties(row):
    return sorted({row[k] for k in ("from_id", "to_id", "reviewer_id") if k in row})


def recommendations(rows, index, *, create_workspace=None):
    if create_workspace is not None:
        clean(create_workspace)
    output = []
    for key, row in rows.items():
        kind, state = row["kind"], row["state"]
        if kind == "stakeholder" or state == "superseded" or (state == "withdrawn" and "administrative_reason" not in row):
            continue
        tickets, possible = row.get("tickets", []), row.get("possible_tickets", [])
        deps = [i for i in row["connections"] if rows[i]["kind"] == "dependency" and rows[i]["state"] == "open"]
        risk = "review" if row["ambiguous"] or possible else "unchecked"
        doubts = list(row["uncertainty"])
        if deps:
            doubts.append("open_dependencies")

        def propose(action, why, target=None):
            item = dict(action=action, motivation=why, evidence=row["refs"], scope=key,
                        revision=row["revision"], stakeholders=parties(row), tickets=tickets,
                        possible_tickets=possible, target=target, duplicate_risk=risk,
                        dependencies=deps, uncertainty=sorted(set(doubts)), next_action=row["next_action"],
                        authorization="review_only_external_action_requires_scoped_authority")
            if action == "follow_up":
                item["draft_text"] = "¿Podemos confirmar el siguiente paso para " + key + "?"
            if action == "create_ticket" and create_workspace:
                intent = dict(type="create_issue", system="linear", workspace=create_workspace,
                              changes={"title":row["summary"]}, evidence_refs=row["refs"])
                item["operation"] = draft(f"create-{key}-v{row['revision']}", intent)
            output.append(item)

        if row.get("tracking") == "discard":
            propose("discard", row["discard_reason"])
            continue
        if row["ambiguous"] or row["invalidated"] or "missing" in row or state == "inferred":
            propose("clarify", "Resolve duplicate, missing terms or uncertain attribution")
            continue
        if row.get("tracking") == "defer" or kind in ("suggestion", "proposal"):
            propose("defer", "No current tracking agreement")
            continue
        if possible:
            for target in possible:
                propose("link_ticket", "Review a proposed identity before creating work", target)
        if row["open"] and (deps or kind == "dependency" or state == "blocked"):
            propose("record_blocker", "Unresolved dependency or explicit block")
        if row["open"] and (row["overdue"] or row["stale"] or kind in
                            ("question", "decision", "follow_up", "delivery", "dependency")):
            propose("follow_up", "Outstanding review, answer, dependency or commitment")
        if row["open"] and not (tickets or possible or deps) and state != "blocked" and row.get("tracking") == "consider":
            propose("create_ticket", "Explicit tracking candidate without a confirmed ticket")
        for target in tickets:
            snapshot = index.get(ticket_key(target))
            other_open = any(i != key and target in r.get("tickets", []) and
                             (r["open"] or r["ambiguous"] or r["invalidated"])
                             for i, r in rows.items())
            if not snapshot or snapshot["officially_closed"] is None:
                propose("clarify", "Obtain a dated official observation", target)
                continue
            if (snapshot["discrepancies"] or snapshot["pending_operations"]
                    or "status_conflict" in doubts or "date_conflict" in doubts):
                propose("clarify", "Reconcile statements and pending operations with tracker", target)
                continue
            if snapshot["officially_closed"]:
                if row["open"] or not snapshot["ready_for_closure"]:
                    propose("reopen", "Inspect unresolved scope after observed administrative closure", target)
            elif kind == "work_item" and state in ("withdrawn", "completed") and other_open:
                propose("clarify", "Resolve other open work sharing this ticket before closing", target)
            elif "administrative_reason" in row:
                propose("administrative_close", row["administrative_reason"], target)
            elif kind == "delivery":
                propose("add_comment", "Review the attributed delivery and its acceptance state", target)
            elif kind == "work_item" and state == "completed":
                if snapshot["ready_for_closure"] and not deps and not row["pending_reviews"]:
                    propose("technical_close", "Local v1 closure checks passed. Refresh official state", target)
                else:
                    propose("clarify", "Resolve closure conditions or outstanding review", target)
            elif row["open"] and kind in ("request", "work_item", "commitment"):
                propose("update_ticket", "Compare current terms with official fields before drafting a delta", target)
    return output
