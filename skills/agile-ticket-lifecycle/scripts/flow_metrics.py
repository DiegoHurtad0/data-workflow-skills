#!/usr/bin/env python3
"""Deterministic elapsed-time metrics for normalized issue history (stdlib only)."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

from local_io import atomic_text


class ValidationError(ValueError):
    """The input cannot support internally consistent metrics."""


def _object(value, field):
    if not isinstance(value, dict):
        raise ValidationError(f"{field} must be an object")
    return value


def _text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field} must be a nonempty string")
    return value


def _timestamp(value, field, optional=False):
    if optional and value is None:
        return None
    if not isinstance(value, str):
        raise ValidationError(f"{field} must be an ISO timestamp with timezone")
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValidationError(f"{field} must be an ISO timestamp with timezone") from exc
    if result.tzinfo is None or result.utcoffset() is None:
        raise ValidationError(f"{field} must include a timezone")
    return result.astimezone(timezone.utc)


def _iso(value):
    return value.isoformat().replace("+00:00", "Z") if value is not None else None


def _hours(delta):
    return round(delta.total_seconds() / 3600, 6)


def _metric(value, quality, definition, reason=None, **extra):
    result = {"hours": value, "quality": quality, "definition": definition}
    if reason:
        result["reason"] = reason
    result.update(extra)
    return result


def _unknown(definition, reason, **extra):
    return _metric(None, "unknown", definition, reason, **extra)


def _intervals(items, field, created, cutoff, statuses=False):
    if not isinstance(items, list):
        raise ValidationError(f"{field} must be an array")
    result, by_id = [], {}
    for index, raw in enumerate(items):
        label = f"{field}[{index}]"
        item = _object(raw, label)
        ident = _text(item.get("id"), f"{label}.id")
        start = _timestamp(item.get("start"), f"{label}.start")
        if "end" not in item:
            raise ValidationError(f"{label}.end is required; null means still open")
        end = _timestamp(item["end"], f"{label}.end", optional=True)
        effective_end = cutoff if end is None else end
        if start < created or start > cutoff or effective_end > cutoff:
            raise ValidationError(f"{label} must be within created_at and snapshot.observed_at")
        if effective_end < start:
            raise ValidationError(f"{label} has a negative duration")
        parsed = {"id": ident, "start": start, "end": end, "effective_end": effective_end}
        if statuses:
            parsed["state_id"] = _text(item.get("state_id"), f"{label}.state_id")
            name = item.get("state_name")
            if name is not None and not isinstance(name, str):
                raise ValidationError(f"{label}.state_name must be string or null")
            parsed["state_name"] = name
        if ident in by_id:
            if by_id[ident] != parsed:
                raise ValidationError(f"Conflicting duplicate interval ID in {field}: {ident}")
            continue
        by_id[ident] = parsed
        result.append(parsed)
    # Stable sort preserves the source order of transitions sharing a timestamp.
    result.sort(key=lambda item: item["start"])
    if statuses:
        prior = None
        for item in result:
            if prior is not None:
                if prior["end"] is None:
                    raise ValidationError("An open status interval must be the final interval")
                if item["start"] < prior["effective_end"]:
                    raise ValidationError("Status intervals overlap")
            prior = item
    return result


def _rules(raw):
    raw = _object(raw, "rules")
    version = raw.get("version")
    if isinstance(version, bool) or not isinstance(version, (str, int)) or version == "":
        raise ValidationError("rules.version must be a nonempty string or integer")
    result = {"version": version}
    for name in ("delivery_state_ids", "cancelled_state_ids", "work_start_state_ids", "active_state_ids"):
        values = raw.get(name)
        if not isinstance(values, list):
            raise ValidationError(f"rules.{name} must be an explicit array of state IDs")
        for value in values:
            _text(value, f"rules.{name}[]")
        if len(values) != len(set(values)):
            raise ValidationError(f"rules.{name} contains duplicate IDs")
        result[name] = set(values)
    delivered, cancelled = result["delivery_state_ids"], result["cancelled_state_ids"]
    if delivered & cancelled:
        raise ValidationError("Delivery and cancelled state IDs must be disjoint")
    if (delivered | cancelled) & (result["work_start_state_ids"] | result["active_state_ids"]):
        raise ValidationError("Work-start and active state IDs cannot also be terminal states")
    return result


def _category(state_id, rules):
    if state_id in rules["delivery_state_ids"]:
        return "delivered"
    if state_id in rules["cancelled_state_ids"]:
        return "cancelled"
    return "open"


def _complete_lifecycle(intervals, rules, created):
    episodes, completions, first_start = [], [], None
    previous_category = None
    reopen_count = resumed_count = 0
    for item in intervals:
        category = _category(item["state_id"], rules)
        opening_reason = None
        if previous_category is None:
            opening_reason = "created"
        elif previous_category != "open" and category == "open":
            if previous_category == "delivered":
                opening_reason = "reopened_after_delivery"
                reopen_count += 1
            else:
                opening_reason = "resumed_after_cancellation"
                resumed_count += 1
        elif previous_category != "open" and category != previous_category:
            opening_reason = "terminal_reclassification"
        if opening_reason:
            episodes.append({
                "episode": len(episodes) + 1,
                "opened_at": _iso(created if previous_category is None else item["start"]),
                "opening_reason": opening_reason,
                "work_started_at": None,
                "completed_at": None,
                "cancelled_at": None,
                "outcome": "open",
                "cycle_hours": None,
            })
        episode = episodes[-1]
        if item["state_id"] in rules["work_start_state_ids"]:
            if first_start is None:
                first_start = item["start"]
            if episode["work_started_at"] is None:
                episode["work_started_at"] = _iso(item["start"])
        if category == "delivered" and previous_category != "delivered":
            completions.append(item["start"])
            episode["completed_at"] = _iso(item["start"])
            episode["outcome"] = "delivered"
            if episode["work_started_at"]:
                start = _timestamp(episode["work_started_at"], "episode.work_started_at")
                episode["cycle_hours"] = _hours(item["start"] - start)
        elif category == "cancelled" and previous_category != "cancelled":
            episode["cancelled_at"] = _iso(item["start"])
            episode["outcome"] = "cancelled"
        previous_category = category
    return {
        "quality": "exact",
        "current_outcome": previous_category,
        "first_work_started_at": _iso(first_start),
        "first_completed_at": _iso(completions[0]) if completions else None,
        "latest_completed_at": _iso(completions[-1]) if completions else None,
        "reopen_count": reopen_count,
        "resumed_after_cancellation_count": resumed_count,
        "episodes": episodes,
    }, first_start, completions


def calculate_metrics(data):
    """Return deterministic JSON-compatible metrics; reject contradictory evidence."""
    data = _object(data, "input")
    if "export_version" in data:
        raise ValidationError("Raw export supplied. Run normalize_history.py first.")
    if data.get("schema_version") != 1 or isinstance(data.get("schema_version"), bool):
        raise ValidationError("schema_version must be 1")
    identity = _object(data.get("identity"), "identity")
    for key in ("system", "workspace", "issue_id", "key"):
        _text(identity.get(key), f"identity.{key}")
    created = _timestamp(data.get("created_at"), "created_at")
    snapshot = _object(data.get("snapshot"), "snapshot")
    cutoff = _timestamp(snapshot.get("observed_at"), "snapshot.observed_at")
    status_id = _text(snapshot.get("status_id"), "snapshot.status_id")
    if cutoff < created:
        raise ValidationError("snapshot.observed_at precedes created_at")
    rules = _rules(data.get("rules"))
    configured = rules["version"] != "unconfigured"
    history = _object(data.get("history"), "history")
    coverage = history.get("coverage")
    if coverage not in ("complete", "partial", "unavailable"):
        raise ValidationError("history.coverage must be complete, partial or unavailable")
    if not isinstance(history.get("pagination_complete"), bool):
        raise ValidationError("history.pagination_complete must be a boolean")
    gaps = history.get("gaps")
    if not isinstance(gaps, list):
        raise ValidationError("history.gaps must be an explicit array")
    for index, gap in enumerate(gaps):
        _text(_object(gap, f"history.gaps[{index}]").get("reason"), f"history.gaps[{index}].reason")
        for bound in ("start", "end"):
            if gap.get(bound) is not None:
                _timestamp(gap[bound], f"history.gaps[{index}].{bound}")
    method = _text(history.get("method"), "history.method")
    covered_from = _timestamp(history.get("covered_from"), "history.covered_from", optional=True)
    covered_until = _timestamp(history.get("covered_until"), "history.covered_until", optional=True)
    extracted_at = _timestamp(history.get("extracted_at"), "history.extracted_at")
    mcp = (method == "linear_mcp" or history.get("source_transport") == "mcp"
           or history.get("pagination_evidence") == "unverifiable")
    if mcp:
        if (identity["system"] != "linear" or method != "linear_mcp"
                or history.get("source_transport") != "mcp" or history.get("source_authority") != "tracker"
                or history.get("pagination_evidence") != "unverifiable" or history["pagination_complete"]
                or coverage == "complete" or extracted_at < cutoff):
            raise ValidationError("Inconsistent MCP provenance, coverage or cutoff")
        _text(history.get("source_ref"), "history.source_ref")
        through = _timestamp(history.get("observed_through"), "observed_through", optional=True)
        if through and through > cutoff:
            raise ValidationError("Inconsistent MCP observation cutoff")
        if history.get("mapping_confidence") == "sourced":
            _text(history.get("mapping_ref"), "mapping_ref")
        else:
            configured = False
    if covered_until and covered_until > extracted_at:
        raise ValidationError("History coverage exceeds extraction")
    if covered_from is not None and covered_until is not None and covered_from > covered_until:
        raise ValidationError("history coverage bounds are reversed")
    intervals = _intervals(data.get("status_intervals"), "status_intervals", created, cutoff, statuses=True)
    if not mcp and any(row.get("id_origin") == "derived" for row in data["status_intervals"]):
        raise ValidationError("Derived connector spans require explicit MCP provenance")
    if mcp and intervals:
        if (not covered_until or not through or covered_until > through
                or covered_from != intervals[0]["start"] or covered_until != intervals[-1]["effective_end"]
                or any(row.get("id_origin") not in ("native", "derived") for row in data["status_intervals"])):
            raise ValidationError("MCP interval bounds or ID provenance missing")
    if intervals and (coverage == "unavailable" or method in ("snapshots", "unavailable")):
        raise ValidationError("Unavailable history and snapshots cannot supply inferred status intervals")
    open_interval = intervals[-1] if intervals and intervals[-1]["end"] is None else None
    if open_interval and open_interval["state_id"] != status_id:
        raise ValidationError("Open interval does not match snapshot.status_id")
    if open_interval and (covered_until is None or covered_until < cutoff):
        raise ValidationError("An open interval requires history coverage through snapshot.observed_at; bound stale intervals at their source cutoff")
    if coverage == "complete":
        if not history["pagination_complete"] or gaps:
            raise ValidationError("Complete history requires complete pagination and no gaps")
        if covered_from is None or covered_from > created or covered_until is None or covered_until < cutoff:
            raise ValidationError("Complete history must cover creation through snapshot.observed_at")
        if not intervals or intervals[0]["start"] != created or open_interval is None:
            raise ValidationError("Complete history needs intervals from creation through the open current state")
        for previous, current in zip(intervals, intervals[1:]):
            if previous["end"] != current["start"]:
                raise ValidationError("Complete history contains an unreported interval gap")
    full = coverage == "complete"
    quality = "exact" if full else "lower_bound"
    per_state = {}
    for item in intervals:
        row = per_state.setdefault(item["state_id"], {"seconds": 0.0, "state_names": set(), "interval_count": 0})
        row["seconds"] += (item["effective_end"] - item["start"]).total_seconds()
        row["interval_count"] += 1
        if item["state_name"] is not None:
            row["state_names"].add(item["state_name"])
    totals = [{
        "state_id": state_id,
        "state_names": sorted(row["state_names"]),
        "hours": round(row["seconds"] / 3600, 6),
        "quality": quality,
        "interval_count": row["interval_count"],
    } for state_id, row in sorted(per_state.items())]
    current_definition = "Elapsed calendar time since the evidenced entry into the currently open state."
    current = _unknown(current_definition, "No evidenced open interval; snapshot updates are not state-entry timestamps.")
    if open_interval:
        current = _metric(_hours(cutoff - open_interval["start"]), "exact", current_definition,
                          state_id=status_id, since=_iso(open_interval["start"]))
    active_definition = "Elapsed calendar time in explicitly selected active state IDs, including waits within those states; never human effort."
    active_rows = [item for item in intervals if item["state_id"] in rules["active_state_ids"]]
    if configured and (full or active_rows):
        active = _metric(round(sum((item["effective_end"] - item["start"]).total_seconds() for item in active_rows) / 3600, 6),
                         quality, active_definition, state_ids=sorted(rules["active_state_ids"]))
    else:
        active = _unknown(active_definition, "Workflow state mappings are unconfigured." if not configured else "Insufficient history to determine active-state elapsed time.",
                          state_ids=sorted(rules["active_state_ids"]))
    lead_definition = "Calendar elapsed from creation to the specified historical delivery entry; cancellation is not delivery."
    cycle_definition = "Calendar elapsed from the first declared work-start entry to the specified delivery; includes closed gaps before redelivery. See episodes for separate cycles."
    work_age_definition = "For a currently open issue, calendar elapsed since its first declared work-start entry; includes any closed gaps before reopening."
    unknown_reason = "Workflow state mappings are unconfigured." if not configured else "Full lifecycle history is unavailable or incomplete."
    lead = {name: _unknown(lead_definition, unknown_reason) for name in ("first_completion", "latest_completion")}
    cycle = {name: _unknown(cycle_definition, unknown_reason) for name in ("first_completion", "latest_completion")}
    work_age = _unknown(work_age_definition, unknown_reason)
    lifecycle = {"quality": "unknown", "reason": unknown_reason,
                 "current_outcome": _category(status_id, rules) if configured else None,
                 "first_work_started_at": None, "first_completed_at": None,
                 "latest_completed_at": None, "reopen_count": None,
                 "resumed_after_cancellation_count": None, "episodes": []}
    if full and configured:
        lifecycle, first_start, completions = _complete_lifecycle(intervals, rules, created)
        for name, completed in (("first_completion", completions[0] if completions else None),
                                ("latest_completion", completions[-1] if completions else None)):
            if completed is None:
                lead[name] = _unknown(lead_definition, "No delivery entry in the complete history.")
                cycle[name] = _unknown(cycle_definition, "No delivery entry in the complete history.")
            else:
                lead[name] = _metric(_hours(completed - created), "exact", lead_definition, completed_at=_iso(completed))
                if first_start is not None and first_start <= completed:
                    cycle[name] = _metric(_hours(completed - first_start), "exact", cycle_definition,
                                          started_at=_iso(first_start), completed_at=_iso(completed))
                else:
                    cycle[name] = _unknown(cycle_definition, "No declared work-start entry before this delivery.")
        if lifecycle["current_outcome"] != "open":
            work_age = _unknown(work_age_definition, "Issue is currently terminal; work-item age applies only to open work.")
        elif first_start is None:
            work_age = _unknown(work_age_definition, "No declared work-start entry in the complete history.")
        else:
            work_age = _metric(_hours(cutoff - first_start), "exact", work_age_definition, started_at=_iso(first_start))
    blocked = {"documented_union_hours": None, "quality": "unknown", "interval_count": None,
               "definition": "Union of explicitly documented blocked intervals. It is not proof of all blocking, and may overlap active-state elapsed time."}
    if "blocked_intervals" in data:
        blocks = _intervals(data["blocked_intervals"], "blocked_intervals", created, cutoff)
        union, seconds = [], 0.0
        for item in blocks:
            start, end = item["start"], item["effective_end"]
            if union and start <= union[-1][1]:
                union[-1][1] = max(union[-1][1], end)
            else:
                union.append([start, end])
        seconds = sum((end - start).total_seconds() for start, end in union)
        blocked.update(documented_union_hours=round(seconds / 3600, 6), quality="documented_only", interval_count=len(blocks))
    return {
        "schema_version": 1,
        "identity": {name: identity[name] for name in ("system", "workspace", "issue_id", "key")},
        "as_of": _iso(cutoff),
        "rules_version": rules["version"],
        "history": {**({k: history[k] for k in ("source_transport", "source_authority", "source_ref",
                    "observed_through", "limitations", "pagination_evidence", "mapping_ref", "mapping_confidence")
                    if k in history} if mcp else {}),
                    "coverage": coverage, "covered_from": _iso(covered_from), "covered_until": _iso(covered_until),
                    "extracted_at": _iso(extracted_at), "pagination_complete": history["pagination_complete"],
                    "gaps": gaps, "method": method},
        "metrics": {
            "creation_age": _metric(_hours(cutoff - created), "exact", "Calendar elapsed since the recorded creation timestamp, including time after closure."),
            "current_state_age": current,
            "total_per_state": {"quality": quality if intervals else "unknown", "states": totals,
                                "definition": "Sum of evidenced intervals per state ID, including re-entry. Partial-history values are lower bounds, not full totals."},
            "lead_time": lead,
            "cycle_time": cycle,
            "work_item_age": work_age,
            "active_state_elapsed": active,
            "blocked": blocked,
        },
        "lifecycle": lifecycle,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="Normalized JSON path, or - for stdin")
    parser.add_argument("--output", help="Write JSON here instead of stdout")
    args = parser.parse_args(argv)
    try:
        if args.input != "-" and args.output and args.output != "-" and Path(args.input).resolve() == Path(args.output).resolve():
            raise ValidationError("output must not overwrite normalized source history")
        raw = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
        result = calculate_metrics(json.loads(raw))
        rendered = json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
        if args.output and args.output != "-":
            atomic_text(Path(args.output), rendered)
        else:
            sys.stdout.write(rendered)
    except (ValidationError, json.JSONDecodeError, OSError) as exc:
        sys.stderr.write(json.dumps({"error": str(exc), "type": "invalid_input"}) + "\n")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
