"""Deterministic projections over the same committed prefix and supplied ticket revisions."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import timedelta
from zoneinfo import ZoneInfo

from operation_log import digest
from stakeholder_actions import parties, recommendations, ticket_index
from stakeholder_model import IDENTITY, calendar_day, check, instant, integer, ticket_key
from stakeholder_reconcile import live_refs, verdict
from ticket_contract import evidence_role

OPEN = {"open", "blocked", "unanswered", "pending", "confirmed", "planned", "produced"}
WORK = {"request", "work_item", "commitment", "deliverable"}


def _matrix(rows, me):
    matrix = {}
    for person, stakeholder in rows.items():
        if stakeholder["kind"] != "stakeholder" or person == me:
            continue
        linked = {i:r for i, r in rows.items() if person in parties(r)}
        def direction(kind, sender, recipient, field=None):
            return [i for i, r in linked.items() if r["kind"] == kind and r.get("from_id") == sender
                    and r.get("to_id") == recipient and (field is None or r.get(field))]
        ids = sorted({ticket_key(t) for r in linked.values() for t in r.get("tickets", [])})
        matrix[person] = dict(
            requested_of_me=direction("request", person, me, "open"),
            promised_by_me=direction("commitment", me, person, "confirmed"),
            delivered_by_me=direction("delivery", me, person, "delivered"),
            awaiting_their_acceptance=[i for i, r in linked.items()
                                       if r.get("reviewer_id") == person and r.get("awaiting_acceptance")],
            asked_by_me=direction("question", me, person, "open"),
            promised_to_me=direction("commitment", person, me, "confirmed"),
            tickets=[dict(zip(IDENTITY, t)) for t in ids],
            support={i:dict(next_action=r["next_action"], evidence=r["refs"]) for i, r in linked.items()})
    return matrix


def build(state, *, as_of, me, timezone, stale_days, since=0, tickets=(), create_workspace=None):
    cutoff, zone = instant(as_of), ZoneInfo(timezone)
    check(integer(since) <= state["revision"] and state["at"] and instant(state["at"]) <= cutoff)
    check(state["items"].get(me, {}).get("kind") == "stakeholder", "Unknown operator")
    threshold = integer(stale_days, 1)
    today = cutoff.astimezone(zone).date()
    index = ticket_index(tickets, as_of)
    reverse, connections = defaultdict(list), defaultdict(set)
    ambiguous = {i for c in state["candidates"] for i in c["pair"]}
    for i, item in sorted(state["items"].items()):
        for t in item.get("tickets", []):
            reverse[ticket_key(t)].append(i)
        for other in item.get("related", []) + [item[k] for k in ("replaces", "delivery_id") if k in item]:
            connections[other].add(i)
            connections[i].add(other)
    rows, refs = {}, state["refs"]
    for i, item in sorted(state["items"].items()):
        kind, status = item["kind"], item["state"]
        live = live_refs(state, item)
        occurrence = refs[item.get("attestation", item["refs"][-1])]
        exact = occurrence.get("occurred_at")
        day = instant(exact).astimezone(zone).date() if exact else None
        current = dict(item, revision=state["versions"][i], connections=sorted(connections[i]),
                       ambiguous=i in ambiguous, updated_at=state["updated"][i], uncertainty=[],
                       occurrence_ref=occurrence["id"], local_day=day.isoformat() if day else None,
                       age_days=(today-day).days if day else None, pending_reviews=[])
        invalid = not live or occurrence["id"] not in live
        if status == "verified" and not any(evidence_role(refs[k]) == "artifact" for k in live):
            invalid = True
        current["invalidated"] = invalid
        trustworthy = not invalid and i not in ambiguous
        current["confirmed"] = status == "confirmed" and trustworthy
        current["delivered"] = status in ("verified", "reported") and trustworthy
        if kind == "delivery":
            answer = verdict(state, i)
            record = state["decisions"].get(i)
            if record and record["id"] in ambiguous:
                answer = "pending"
            current.update(acceptance=answer, awaiting_acceptance=current["delivered"] and answer != "accepted")
        current["open"] = (status in OPEN or current.get("awaiting_acceptance", False)) and trustworthy
        current["stale"] = current["open"] and (cutoff - instant(state["updated"][i])).days >= threshold
        due = item.get("agreed_date") or item.get("promised_date")
        current["overdue"] = bool(current["confirmed"] and due and calendar_day(due) < today)
        if current["open"] and kind in WORK and not item.get("tickets"):
            title = digest(item["summary"].casefold())
            possible = {ticket_key(t) for t in item.get("possible_tickets", [])}
            possible.update(t for t, snapshot in index.items() if snapshot["title_digest"] == title)
            if possible:
                current["possible_tickets"] = [dict(zip(IDENTITY, t)) for t in sorted(possible)]
        doubts = current["uncertainty"]
        if not exact:
            doubts.append("limited_time")
        if not trustworthy:
            doubts.append("review_evidence_or_identity")
        if "missing" in item:
            doubts.append("missing_information")
        if status == "inferred":
            doubts.append("inferred")
        if kind == "delivery" and "reviewer_id" not in item:
            doubts.append("unknown_reviewer")
        if item.get("promised_date") and item.get("agreed_date") and item["promised_date"] != due:
            doubts.append("different_agreed_date")
        for target in item.get("tickets", []):
            snapshot = index.get(ticket_key(target), {})
            doubts.append("unknown_freshness" if snapshot else "missing_snapshot")
            if item.get("claimed_status_id") and snapshot.get("status_id") and (
                    item["claimed_status_id"] != snapshot["status_id"]):
                doubts.append("status_conflict")
            if due and snapshot.get("official_due_date") and due != snapshot["official_due_date"]:
                doubts.append("date_conflict")
            if snapshot.get("discrepancies") or snapshot.get("closure_conflict"):
                doubts.append("ticket_discrepancy")
        current["uncertainty"] = sorted(set(doubts))
        rows[i] = current
    for i, row in rows.items():
        row["pending_reviews"] = [k for k in row["connections"] if rows[k].get("awaiting_acceptance")]
    def select(condition):
        return [i for i, r in rows.items() if condition(r)]
    def opened(kind):
        return select(lambda r: r["kind"] == kind and r["open"])
    changes = [h for h in state["history"] if h["revision"] > since]
    coverage = dict(runs=state["coverage"], checkpoints=state["checkpoints"],
                    imprecise=state["uncertainty"], candidates=state["candidates"],
                    sync_status="unknown", missing_in_last_run=sorted(set(state["sources"]) -
                                                                     set(state["history"][-1]["sources"])))
    for snapshot in index.values():
        snapshot.pop("title_digest")
    ticket_coverage = [dict(identity=dict(zip(IDENTITY, k)), items=reverse[k], snapshot=index.get(k))
                       for k in sorted(set(reverse) | set(index))]
    last_runs = {r["id"]:r for r in state["coverage"]}
    for row in rows.values():
        sources = {refs[k]["source_id"] for k in row["refs"]}
        if any(set(last_runs[k]["held"]) - {"already_covered"} for k in sources):
            row["uncertainty"].append("incomplete_source")
        if sources.intersection(coverage["missing_in_last_run"]):
            row["uncertainty"].append("source_not_rechecked")
    actions = recommendations(rows, index, create_workspace=create_workspace)
    follow = [a for a in actions if a["action"] == "follow_up"]
    views = dict(stakeholder_matrix=_matrix(rows, me), open_requests=opened("request"),
                 my_commitments=select(lambda r: r["confirmed"] and r["from_id"] == me),
                 commitments_from_others=select(lambda r: r["confirmed"] and r["from_id"] != me
                                                and r["to_id"] == me),
                 unanswered_questions=opened("question"), pending_decisions=opened("decision"),
                 open_dependencies=opened("dependency"),
                 delivered_awaiting_acceptance=select(lambda r: r.get("awaiting_acceptance")),
                 work_without_tickets=select(lambda r: r["kind"] in WORK and r["open"] and not r.get("tickets")),
                 ticket_coverage=ticket_coverage, overdue_commitments=select(lambda r: r["overdue"]),
                 stale_items=select(lambda r: r["stale"]), follow_up_recommendations=follow,
                 changes_since_review=changes, source_coverage=coverage)
    blockers = select(lambda r: r["open"] and (r["kind"] == "dependency" or r["state"] == "blocked"))
    review = select(lambda r: r["uncertainty"] or r["stale"] or r["overdue"] or r.get("awaiting_acceptance"))
    work = {i:r for i, r in rows.items() if r["kind"] != "stakeholder"}
    meta = dict(version=1, as_of=as_of, revision=state["revision"], since_revision=since,
                timezone=timezone, stale_days=threshold, me=me, authority="read_only")
    portfolio = dict(meta=meta, items=work, ticket_relationships=ticket_coverage, coverage=coverage)
    # Keep operator notes out of the aggregate projection.
    recent = [{k:h[k] for k in ("revision", "at", "changed", "sources")} for h in changes]
    ecc = dict(meta=meta, counts=dict(Counter(r["kind"] for r in work.values())),
               states=dict(Counter(r["state"] for r in work.values())),
               aging={i:r["age_days"] for i, r in work.items()}, blockers=blockers,
               changes=recent, coverage=coverage, review_required=review,
               uncertainty={i:r["uncertainty"] for i, r in work.items() if r["uncertainty"]})
    daily = dict(meta=meta, yesterday=[i for i,r in work.items() if r["local_day"] == str(today-timedelta(days=1))],
                 today=[i for i,r in work.items() if r["local_day"] == str(today)],
                 undated=[i for i,r in work.items() if not r["local_day"]],
                 blockers=blockers, deliveries=select(lambda r:r["delivered"]), follow_ups=follow,
                 pending_input=select(lambda r:r["open"] and (r.get("reviewer_id") not in (None, me)
                                      or (r["kind"] in ("question", "decision") and r.get("from_id") == me)
                                      or (r["confirmed"] and r.get("to_id") == me))),
                 coverage=coverage, communication="draft_only")
    return dict(meta=meta, views=views, items=rows, evidence=refs, recommendations=actions,
                portfolio=portfolio, ecc=ecc, daily=daily)


def markdown(report):
    lines = ["# Stakeholder review", "", f"Revision {report['meta']['revision']} · {report['meta']['as_of']}",
             "", "Read only. Synchronization and tracker freshness are unknown."]
    rows = report["items"]
    def describe(key):
        row = rows[key]
        return f"- {key} · {row['summary']} · {row['next_action']} · {', '.join(row['refs'])}"
    for name, data in report["views"].items():
        lines += ["", "## " + name.replace("_", " ").title()]
        if name == "stakeholder_matrix":
            for key, entry in data.items():
                lines.append("### " + key)
                for k, ids in entry.items():
                    if k not in ("support", "tickets") and ids:
                        lines.append("- " + k.replace("_", " ") + " · " + ", ".join(ids))
                lines.extend(describe(i) for i in entry["support"])
        elif name == "ticket_coverage":
            for row in data:
                lines.append("- " + "/".join(ticket_key(row["identity"])) + " · " + ", ".join(row["items"]))
        elif name == "source_coverage":
            for run in data["runs"]:
                lines.append(f"- {run['id']} · {run['through']} · {run['status']} · " + ", ".join(run["held"]))
            for c in data["candidates"]:
                lines.append("- Review " + " / ".join(c["pair"]) + " · " + c["reason"])
        elif name == "changes_since_review":
            for r in data:
                lines.append(f"- {r['revision']} · {r['operation_id']} · " + ", ".join(r["changed"]))
                for delta in r["deltas"]:
                    if delta["previous_state"]:
                        lines.append("  - " + delta["id"] + " · " + ", ".join(delta["fields"]) +
                                     " · " + delta["reason"])
        elif name == "follow_up_recommendations":
            lines.extend("- Draft · " + r["draft_text"] for r in data)
        else:
            lines.extend(describe(i) for i in data)
        if not data:
            lines.append("—")
    lines += ["", "## Review before any action"]
    for action in report["recommendations"]:
        target = "/".join(ticket_key(action["target"])) if action["target"] else "—"
        lines.append(f"- {action['action']} · {action['scope']} · {target} · {action['motivation']} · "
                     f"{action['next_action']} · {', '.join(action['uncertainty']) or '—'}")
    return "\n".join(lines)
