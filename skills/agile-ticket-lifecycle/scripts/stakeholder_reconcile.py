"""Fold committed batches. Never infer disappearance, authorship or text equivalence."""
from __future__ import annotations

from copy import deepcopy
from difflib import SequenceMatcher
from itertools import combinations
import re

from operation_log import digest
from stakeholder_model import (check, clean, fields, graph, identifiers, instant, integer,
                               records, reference, source)
from ticket_contract import evidence_role


def empty():
    return dict(revision=0, items={}, versions={}, updated={}, created={}, refs={}, sources={},
                operations={}, attempts={}, events={}, history=[], coverage=[], checkpoints={},
                candidates=[], distinct={}, decisions={}, uncertainty=[], at=None)


def normalize(batch):
    fields(batch, "version at coverage refs changes", "distinctions")
    check(integer(batch["version"]) == 1)
    data = deepcopy(batch)
    for name in ("coverage", "refs", "changes"):
        records(data[name])
        data[name].sort(key=lambda r: r["id"])
    for event in data["changes"]:
        fields(event, "id expected item", "reason")
        # Even an unchanged item can carry new metadata into the committed batch.
        if "reason" in event:
            clean(event["reason"], prose=True)
        row = event["item"]
        check(isinstance(row, dict))
        if "related" in row:
            row["related"] = identifiers(row["related"])
        for label in ("tickets", "possible_tickets"):
            if label in row:
                check(isinstance(row[label], list))
                row[label].sort(key=digest)
    return data


def live_refs(state, row):
    retired = {r["supersedes"] for r in state["refs"].values() if "supersedes" in r}
    return [key for key in row["refs"] if key not in retired]


def scope(state, delivery):
    items = state["items"]
    linked = {delivery, *items[delivery].get("related", [])}
    linked.update(i for i, r in items.items() if delivery in r.get("related", []))
    return {i: state["versions"][i] for i in sorted(linked) if items[i]["kind"] != "acceptance"}


def verdict(state, delivery):
    answer = state["decisions"].get(delivery)
    if not answer or answer["scope"] != scope(state, delivery):
        return "pending"
    row = state["items"][answer["id"]]
    if row["attestation"] not in live_refs(state, row):
        return "pending"
    return row["state"]


def _observe(state, data, at):
    coverage = records(data["coverage"])
    check(coverage, "Declare source coverage")
    for key, row in coverage.items():
        identity = source(row, at)
        check(state["sources"].setdefault(key, identity) == identity, "Source scope changed")
    check(len(set(state["sources"].values())) == len(state["sources"]), "Aliased source")
    incoming = records(data["refs"])
    refs = state["refs"]
    for key, row in incoming.items():
        reference(row, at)
        window = coverage.get(row["source_id"])
        check(window and window["status"] != "unavailable", "Undeclared or unavailable source")
        check(refs.setdefault(key, row) == row, "Immutable observation ID reused")
    replaced = set()
    for row in refs.values():
        if "supersedes" in row:
            key = row["supersedes"]
            old = refs.get(key)
            check(old and key not in replaced and old["source_id"] == row["source_id"]
                  and old.get("native_id", old["source_ref"]) == row.get("native_id", row["source_ref"]),
                  "Conflicting evidence correction")
            check(old["precision"] != "exact" or row["precision"] == "exact",
                  "Keep the exact time and append weaker observations independently")
            replaced.add(key)
    state["uncertainty"] = sorted(k for k, r in refs.items()
                                  if k not in replaced and r["precision"] != "exact")
    return coverage


def _revise(state, data):
    items, refs = state["items"], state["refs"]
    changed, deltas = [], []
    for event in data["changes"]:
        row = event["item"]
        key = clean(row.get("id"))
        signature = digest(event)
        if event["id"] in state["events"]:
            check(state["events"][event["id"]] == signature, "Event ID collision")
            continue
        state["events"][event["id"]] = signature
        version = integer(event["expected"])
        if key in items and digest(items[key]) == digest(row) and version <= state["versions"][key]:
            continue
        check(key not in changed and version == state["versions"].get(key, 0), "Stale item revision")
        check(identifiers(row.get("refs")) and row["refs"][0] in refs)
        if version:
            old = items[key]
            check("reason" in event and old != row, "Explain each actual correction")
            check(all(old[k] == row.get(k) for k in ("anchor", "kind"))
                  and row["refs"][0] == old["refs"][0], "Unstable origin")
            if row.get("attestation") and row["attestation"] == old.get("attestation"):
                check(all(old.get(k) == row.get(k) for k in
                          ("summary", "from_id", "to_id", "promised_date", "agreed_date",
                           "delivery_id", "delivery_revision", "state", "related")),
                      "Changed terms require a new statement")
        else:
            state["created"][key] = data["at"]
        prior = items.get(key, {})
        deltas.append(dict(id=key, revision=version + 1, previous_state=prior.get("state"),
                           state=row.get("state"), reason=event.get("reason"),
                           fields=sorted(k for k in prior.keys() | row.keys() if prior.get(k) != row.get(k))))
        items[key] = row
        state["updated"][key] = data["at"]
        state["versions"][key] = version + 1
        changed.append(key)
    graph(items, refs)
    for key in changed:
        row = items[key]
        current = live_refs(state, row)
        check(current and row.get("attestation", current[0]) in current, "Retired evidence")
        if row["kind"] == "delivery" and row["state"] == "verified":
            check(any(evidence_role(refs[k]) == "artifact" for k in current), "Retired artifact")
    previous = state["decisions"]
    decisions = {}
    for key, row in items.items():
        if row["kind"] != "acceptance" or row["state"] not in ("accepted", "rejected"):
            continue
        delivery = row["delivery_id"]
        check(delivery not in decisions, "Conflicting verdicts need supersession")
        prior = previous.get(delivery)
        if prior and prior["id"] == key and prior["ref"] == row["attestation"]:
            decisions[delivery] = prior
        else:
            check(row["delivery_revision"] == state["versions"][delivery]
                  and items[delivery]["state"] in ("reported", "verified"), "Stale delivery")
            statement = refs[row["attestation"]]
            check(not prior or prior["ref"] != row["attestation"], "Reused acceptance")
            delivery_ref = refs[items[delivery]["refs"][-1]]
            if "occurred_at" in statement and "occurred_at" in delivery_ref:
                check(instant(statement["occurred_at"]) >= instant(delivery_ref["occurred_at"]),
                      "Acceptance precedes delivery")
            decisions[delivery] = dict(id=key, ref=row["attestation"], scope=scope(state, delivery))
    state["decisions"] = decisions
    return changed, deltas


def _matches(state, distinctions):
    rows = state["items"]
    check(isinstance(distinctions, list))
    for review in distinctions:
        fields(review, "pair reason ref")
        pair = tuple(identifiers(review["pair"]))
        check(len(pair) == 2 and list(pair) in [c["pair"] for c in state["candidates"]]
              and clean(review["ref"]) in state["refs"], "Unknown review")
        clean(review["reason"], prose=True)
        state["distinct"].setdefault(pair[0], {})[pair[1]] = [state["versions"][k] for k in pair]
    candidates = []
    for a, b in combinations(sorted(rows), 2):
        x, y = rows[a], rows[b]
        if x["kind"] != y["kind"] or {x["state"], y["state"]} & {"withdrawn", "superseded"}:
            continue
        if state["distinct"].get(a, {}).get(b) == [state["versions"][a], state["versions"][b]]:
            continue
        u, v = (state["refs"][r["refs"][0]] for r in (x, y))
        same_source = u["source_id"] == v["source_id"]
        same_message = u.get("native_id", u["source_ref"]) == v.get("native_id", v["source_ref"])
        weak = "native_id" not in u or "native_id" not in v
        left, right = (re.sub(r"\W+", " ", r["summary"].casefold()).strip() for r in (x, y))
        if same_source and same_message and x["anchor"] == y["anchor"]:
            why = "origin_collision"
        elif left == right:
            why = "same_summary"
        elif weak and same_source and x["anchor"] == y["anchor"]:
            why = "weak_anchor"
        elif SequenceMatcher(None, left, right, autojunk=False).ratio() >= 0.82:
            why = "similar_summary"
        else:
            continue
        candidates.append(dict(pair=[a, b], reason=why))
    state["candidates"] = candidates


def _coverage(state, coverage):
    held = {state["refs"][i]["source_id"] for i in state["uncertainty"]}
    ambiguous = {state["refs"][i]["source_id"] for c in state["candidates"]
                 for k in c["pair"] for i in state["items"][k]["refs"]}
    for key, row in coverage.items():
        cursor = state["checkpoints"].get(key)
        reasons = []
        if row["status"] != "complete":
            reasons.append(row["status"])
        if key in held:
            reasons.append("imprecise_references")
        if key in ambiguous:
            reasons.append("review_candidates")
        first = next((r["start"] for r in state["coverage"] if r["id"] == key), row["start"])
        if instant(row["start"]) > instant(cursor or first):
            reasons.append("gap")
        if cursor and instant(row["through"]) <= instant(cursor):
            reasons.append("already_covered")
        if not reasons:
            state["checkpoints"][key] = row["through"]
        state["coverage"].append(dict(**row, revision=state["revision"], held=reasons,
                                      checkpoint=state["checkpoints"].get(key)))


def fold(state, data, operation, attempt):
    """Internal replay on a private copy. Publish only after a successful commit."""
    at = instant(data["at"])
    check(not state["at"] or instant(state["at"]) <= at, "Run time regressed")
    check(clean(operation) not in state["operations"] and clean(attempt) not in state["attempts"],
          "Operation or attempt collision")
    state["revision"] += 1
    state["operations"][operation] = dict(revision=state["revision"], content_hash=digest(data))
    state["attempts"][attempt] = operation
    coverage = _observe(state, data, at)
    changed, deltas = _revise(state, data)
    _matches(state, data.get("distinctions", []))
    _coverage(state, coverage)
    state["history"].append(dict(revision=state["revision"], operation_id=operation, attempt_id=attempt,
                                 at=data["at"], changed=changed, deltas=deltas,
                                 references=[r["id"] for r in data["refs"]],
                                 sources=sorted(coverage), events=[e["id"] for e in data["changes"]]))
    state["at"] = data["at"]
