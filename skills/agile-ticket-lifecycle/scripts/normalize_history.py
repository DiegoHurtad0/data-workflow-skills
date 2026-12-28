#!/usr/bin/env python3
"""Normalize saved Jira changelog pages or Linear state-history spans, offline.

See references/tracker-adapters.md for export_version=1. No network access,
credentials, wall-clock defaults, or transitions inferred from updatedAt.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path


class ExportError(ValueError):
    """An export cannot be interpreted without inventing history."""


def object_value(value, label):
    if not isinstance(value, dict):
        raise ExportError(f"{label} must be an object")
    return value


def text_value(value, label, nullable=False):
    if value is None and nullable:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ExportError(f"{label} must be a nonempty string")
    return value


def timestamp(value, label):
    value = text_value(value, label)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ExportError(f"{label} must be an ISO timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ExportError(f"{label} must include a timezone")
    return parsed


def integer(value, label, minimum=0):
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ExportError(f"{label} must be an integer >= {minimum}")
    return value


def fingerprint(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def gap(reason, start=None, end=None):
    result = {"reason": reason}
    if start is not None:
        result["start"] = start
    if end is not None:
        result["end"] = end
    return result


def read_gaps(values):
    if not isinstance(values, list):
        raise ExportError("history.gaps must be an array")
    result = []
    for value in values:
        value = object_value(value, "history gap")
        item = gap(text_value(value.get("reason"), "gap.reason"))
        for bound in ("start", "end"):
            if value.get(bound) is not None:
                timestamp(value[bound], f"gap.{bound}")
                item[bound] = value[bound]
        if "start" in item and "end" in item:
            if timestamp(item["end"], "gap.end") < timestamp(item["start"], "gap.start"):
                raise ExportError("gap ends before it starts")
        result.append(item)
    return result


def read_rules(value):
    value = object_value(value, "rules")
    result = {"version": text_value(value.get("version", "unconfigured"), "rules.version")}
    for key in ("delivery_state_ids", "cancelled_state_ids", "work_start_state_ids", "active_state_ids"):
        if result["version"] != "unconfigured" and key not in value:
            raise ExportError(f"Configured rules require explicit rules.{key}")
        ids = value.get(key, [])
        if not isinstance(ids, list):
            raise ExportError(f"rules.{key} must be an array")
        result[key] = list(dict.fromkeys(text_value(item, f"rules.{key} id") for item in ids))
    return result


def metadata(data):
    object_value(data, "export")
    if type(data.get("export_version")) is not int or data.get("export_version") != 1:
        raise ExportError("export_version must be 1")
    system = data.get("system")
    if system not in ("jira", "linear"):
        raise ExportError("system must be jira or linear")
    issue = object_value(data.get("issue"), "issue")
    if system == "jira":
        fields = object_value(issue.get("fields"), "issue.fields")
        created = fields.get("created")
        state = object_value(fields.get("status"), "issue.fields.status")
        key = issue.get("key")
    else:
        created = issue.get("createdAt")
        state = object_value(issue.get("state"), "issue.state")
        key = issue.get("identifier")
    observed = data.get("observed_at")
    if timestamp(observed, "observed_at") < timestamp(created, "issue creation"):
        raise ExportError("snapshot precedes issue creation")
    history = object_value(data.get("history"), "history")
    requested = history.get("coverage")
    if requested not in ("complete", "partial", "unavailable"):
        raise ExportError("history.coverage must be complete, partial or unavailable")
    extracted = history.get("extracted_at")
    extracted_dt = timestamp(extracted, "history.extracted_at")
    start, end = history.get("covered_from"), history.get("covered_until")
    if requested != "unavailable":
        start_dt = timestamp(start, "history.covered_from")
        end_dt = timestamp(end, "history.covered_until")
        if start_dt < timestamp(created, "issue creation") or end_dt < start_dt:
            raise ExportError("invalid declared coverage bounds")
        if end_dt > timestamp(observed, "observed_at") or end_dt > extracted_dt:
            raise ExportError("coverage extends beyond its snapshot or extraction")
    elif start is not None or end is not None:
        raise ExportError("unavailable history must have null coverage bounds")
    return {
        "schema_version": 1,
        "identity": {
            "system": system,
            "workspace": text_value(data.get("workspace"), "workspace"),
            "issue_id": text_value(issue.get("id"), "issue.id"),
            "key": text_value(key, "issue key/identifier"),
        },
        "created_at": created,
        "snapshot": {
            "observed_at": observed,
            "status_id": text_value(state.get("id"), "snapshot status id"),
            "status_name": text_value(state.get("name"), "snapshot status name", nullable=True),
        },
        "history": {
            "coverage": requested, "covered_from": start, "covered_until": end,
            "extracted_at": extracted, "pagination_complete": False,
            "gaps": read_gaps(history.get("gaps", [])),
            "method": "jira_changelog" if system == "jira" else "linear_state_history",
        },
        "status_intervals": [],
        "rules": read_rules(data.get("rules", {})),
    }


def jira_pages(pages):
    """Return contiguous page runs, verified pagination, and explicit omissions."""
    unique = {}
    total = None
    for page in pages:
        page = object_value(page, "Jira page")
        request = object_value(page.get("request"), "Jira request")
        response = object_value(page.get("response"), "Jira response")
        offset = integer(response.get("startAt"), "response.startAt")
        if integer(request.get("startAt"), "request.startAt") != offset:
            raise ExportError("Jira request/response offset mismatch")
        count = integer(response.get("total"), "response.total")
        if total is not None and total != count:
            raise ExportError("Jira totals changed between pages; export again")
        total = count
        values = response.get("values")
        if not isinstance(values, list) or not isinstance(response.get("isLast"), bool):
            raise ExportError("Jira response needs values[] and isLast")
        stop = offset + len(values)
        if stop > count or response["isLast"] != (stop == count):
            raise ExportError("Jira page bounds and isLast disagree")
        if not values and not response["isLast"]:
            raise ExportError("Jira nonterminal page made no progress")
        if offset in unique and fingerprint(unique[offset]) != fingerprint(response):
            raise ExportError("conflicting duplicate Jira page")
        unique[offset] = response
    if not unique:
        return [], False, [gap("no_changelog_pages")]
    runs, gaps, previous_stop = [], [], 0
    for offset, response in sorted(unique.items()):
        if offset < previous_stop:
            raise ExportError("overlapping Jira page ranges")
        if offset > previous_stop:
            gaps.append(gap(f"missing_jira_page_range:{previous_stop}:{offset}"))
        if not runs or offset != previous_stop:
            runs.append({"records": [], "terminal": False})
        runs[-1]["records"].extend(response["values"])
        runs[-1]["terminal"] = response["isLast"]
        previous_stop = offset + len(response["values"])
    if previous_stop < total:
        gaps.append(gap(f"missing_jira_page_range:{previous_stop}:{total}"))
    return runs, not gaps and min(unique) == 0 and previous_stop == total, gaps


def jira_intervals(pages, result):
    runs, proof, gaps = jira_pages(pages)
    history, snapshot = result["history"], result["snapshot"]
    cutoff = history["covered_until"]
    initial_ok = (proof and history["coverage"] == "complete" and not history["gaps"]
                  and timestamp(history["covered_from"], "coverage") == timestamp(result["created_at"], "creation"))
    seen, previous_time, intervals = {}, None, []
    for run in runs:
        events = []
        for record in run["records"]:
            record = object_value(record, "Jira changelog")
            record_id = text_value(record.get("id"), "changelog.id")
            if record_id in seen:
                message = "conflicting" if seen[record_id] != fingerprint(record) else "repeated across page positions"
                raise ExportError(f"Jira changelog id {message}; export a stable page sequence")
            seen[record_id] = fingerprint(record)
            event_time = timestamp(record.get("created"), "changelog.created")
            if event_time < timestamp(result["created_at"], "creation") or event_time > timestamp(cutoff, "coverage end"):
                raise ExportError("Jira changelog falls outside creation/cutoff")
            if previous_time is not None and event_time < previous_time:
                raise ExportError("Jira changelogs must be oldest-first in page order")
            previous_time = event_time
            items = record.get("items")
            if not isinstance(items, list):
                raise ExportError("changelog.items must be an array")
            for index, item in enumerate(items):
                item = object_value(item, "changelog item")
                if item.get("fieldId") is None and item.get("field") == "status":
                    raise ExportError("status-like changelog lacks fieldId; unsupported export schema")
                if item.get("fieldId") != "status":
                    continue
                before = text_value(item.get("from"), "status.from", nullable=True)
                after = text_value(item.get("to"), "status.to")
                if before == after:
                    continue
                events.append({
                    "id": f"jira:{record_id}:{index}", "start": record["created"],
                    "before": before,
                    "before_name": text_value(item.get("fromString"), "status.fromString", nullable=True),
                    "state_id": after,
                    "state_name": text_value(item.get("toString"), "status.toString", nullable=True),
                })
        current = None
        if initial_ok and events and events[0]["before"] is not None:
            current = {
                "id": f"jira:initial:{result['identity']['issue_id']}",
                "state_id": events[0]["before"], "state_name": events[0]["before_name"],
                "start": result["created_at"], "end": None,
            }
        elif initial_ok and not events and timestamp(cutoff, "cutoff") == timestamp(snapshot["observed_at"], "observed_at"):
            current = {
                "id": f"jira:initial:{result['identity']['issue_id']}",
                "state_id": snapshot["status_id"], "state_name": snapshot["status_name"],
                "start": result["created_at"], "end": None,
            }
        for event in events:
            if current is not None:
                if event["before"] != current["state_id"]:
                    raise ExportError("Jira status chain is inconsistent inside captured pages")
                current["end"] = event["start"]
                intervals.append(current)
            current = {key: event[key] for key in ("id", "state_id", "state_name", "start")}
            current["end"] = None
        if current is not None:
            if run["terminal"]:
                is_current = timestamp(cutoff, "cutoff") == timestamp(snapshot["observed_at"], "observed_at")
                if is_current and current["state_id"] != snapshot["status_id"]:
                    raise ExportError("Jira latest state disagrees with issue snapshot")
                current["end"] = None if is_current else cutoff
            else:
                current["end"] = run["records"][-1]["created"]
            intervals.append(current)
    return intervals, proof, gaps


def linear_span(node, derived=False):
    node = object_value(node, "Linear state span")
    span_id = node.get("id")
    if not derived or span_id is not None:
        text_value(span_id, "span.id")
    state_id = node.get("stateId")
    if state_id is None and derived and isinstance(node.get("state"), dict):
        state_id = node["state"].get("id")
    text_value(state_id, "span.stateId")
    if "endedAt" not in node:
        raise ExportError("Linear span must include endedAt, explicitly null when open")
    state = node.get("state")
    if state is not None:
        state = object_value(state, "span.state")
        if state.get("id") is not None and state["id"] != state_id:
            raise ExportError("Linear span stateId and state.id disagree")
    span = {
        "id": span_id, "state_id": state_id,
        "state_name": text_value(state.get("name") if state else None, "span.state.name", nullable=True),
        "start": node.get("startedAt"), "end": node.get("endedAt"),
    }
    timestamp(span["start"], "span.startedAt")
    if span["end"] is not None:
        timestamp(span["end"], "span.endedAt")
    return span


def linear_intervals(pages, result):
    unique = {}
    for page in pages:
        page = object_value(page, "Linear page")
        request = object_value(page.get("request"), "Linear request")
        if "after" not in request:
            raise ExportError("Linear request must record after, including null for the first page")
        after = text_value(request["after"], "request.after", nullable=True)
        response = object_value(page.get("response"), "Linear response")
        info = object_value(response.get("pageInfo"), "Linear pageInfo")
        nodes = response.get("nodes")
        if not isinstance(nodes, list) or not isinstance(info.get("hasNextPage"), bool):
            raise ExportError("Linear response needs nodes[] and pageInfo.hasNextPage")
        end_cursor = text_value(info.get("endCursor"), "pageInfo.endCursor", nullable=True)
        if info["hasNextPage"] and (not nodes or end_cursor is None or end_cursor == after):
            raise ExportError("Linear nonterminal page made no cursor progress")
        if after in unique and fingerprint(unique[after]) != fingerprint(response):
            raise ExportError("conflicting duplicate Linear page")
        unique[after] = response
    gaps, visited, cursor, terminal = [], set(), None, False
    while cursor in unique:
        if cursor in visited:
            raise ExportError("Linear cursor cycle")
        visited.add(cursor)
        info = unique[cursor]["pageInfo"]
        if not info["hasNextPage"]:
            terminal = True
            break
        cursor = info["endCursor"]
    if None not in unique:
        gaps.append(gap("missing_linear_first_page"))
    if not terminal:
        gaps.append(gap("missing_linear_terminal_page_or_cursor_link"))
    if len(visited) != len(unique):
        gaps.append(gap("disconnected_linear_pages"))
    spans = {}
    for response in unique.values():
        for node in response["nodes"]:
            span = linear_span(node)
            span_id = span["id"]
            if span_id in spans:
                if spans[span_id] != span:
                    raise ExportError("conflicting duplicate Linear span")
                gaps.append(gap("linear_span_repeated_across_pages"))
            spans[span_id] = span
    cutoff = result["history"]["covered_until"]
    for span in spans.values():
        if span["end"] is None and timestamp(cutoff, "cutoff") < timestamp(result["snapshot"]["observed_at"], "observed_at"):
            span["end"] = cutoff
    intervals = sorted(spans.values(), key=lambda item: (timestamp(item["start"], "start"), item["end"] is None))
    return intervals, not gaps and terminal, gaps


def validate_intervals(intervals, result, blocked=False):
    created = timestamp(result["created_at"], "creation")
    observed = timestamp(result["snapshot"]["observed_at"], "observed_at")
    cutoff = observed if blocked else timestamp(result["history"]["covered_until"], "coverage end")
    dedup, previous_end, gaps = {}, None, []
    for index, interval in enumerate(intervals):
        object_value(interval, "interval")
        item_id = text_value(interval.get("id"), "interval.id")
        if item_id in dedup:
            if dedup[item_id] != interval:
                raise ExportError("conflicting duplicate interval")
            continue
        start = timestamp(interval.get("start"), "interval.start")
        end = timestamp(interval["end"], "interval.end") if interval.get("end") is not None else cutoff
        if start < created or end < start or end > cutoff:
            raise ExportError("interval has invalid creation/cutoff bounds")
        if not blocked:
            if interval.get("end") is None and index != len(intervals) - 1:
                raise ExportError("only the final status interval may be open")
            if previous_end is not None and start < previous_end:
                raise ExportError("status intervals overlap")
            if previous_end is not None and start > previous_end:
                gaps.append(gap("uncaptured_status_interval", list(dedup.values())[-1]["end"], interval["start"]))
            if interval.get("end") is None and cutoff != observed:
                raise ExportError("open interval cannot outlive observed history coverage")
            previous_end = end
        dedup[item_id] = interval
    return list(dedup.values()), gaps


def mcp_export(data):
    """Receive observed spans directly. There are no pages to reconstruct."""
    if data.get("system") != "linear" or data.get("source_authority") != "tracker":
        raise ExportError("MCP history requires a direct Linear tracker observation")
    meta = object_value(data.get("history"), "history")
    if any(key in obj for obj in (data, meta) for key in ("pages", "pageInfo", "hasNextPage",
                                                          "pagination_complete", "covered_from", "covered_until")):
        raise ExportError("Use observed_through only for MCP, never native page or coverage assertions")
    rows = data.get("stateHistory", [])
    if not isinstance(rows, list):
        raise ExportError("stateHistory must be an array")
    coverage = "partial" if rows else "unavailable"
    if meta.get("coverage", coverage) != coverage:
        raise ExportError("MCP coverage disagrees with observed spans")
    extracted = timestamp(meta.get("extracted_at"), "extraction")
    observed = timestamp(data.get("observed_at"), "snapshot")
    if extracted < observed:
        raise ExportError("MCP snapshot is later than extraction")
    through = meta.get("observed_through")
    if rows or through is not None:
        if timestamp(through, "observed_through") > observed:
            raise ExportError("History exceeds snapshot cutoff")
    spans = [linear_span(row, derived=True) for row in rows]
    spans.sort(key=lambda row: (timestamp(row["start"], "start"), row["end"] is None))
    bounds = dict(meta, coverage=coverage, covered_from=spans[0]["start"] if spans else None,
                  covered_until=through if spans else None)
    result = metadata(dict(data, history=bounds))
    history = result["history"]
    limitations = meta.get("limitations", [])
    if not isinstance(limitations, list):
        raise ExportError("limitations must be an array")
    history.update(method="linear_mcp", source_transport="mcp", source_authority="tracker",
                   source_ref=text_value(data.get("source_ref"), "source_ref"),
                   pagination_evidence="unverifiable", observed_through=through,
                   limitations=[text_value(s, "limitation") for s in limitations],
                   mapping_confidence="unverified")
    if "mapping_ref" in meta:
        if result["rules"]["version"] == "unconfigured":
            raise ExportError("A mapping reference requires configured rules")
        history.update(mapping_ref=text_value(meta["mapping_ref"], "mapping_ref"), mapping_confidence="sourced")
    unique = {}
    for row in spans:
        row["id_origin"] = "native" if row["id"] is not None else "derived"
        if row["id"] is None:
            key = [data["workspace"], result["identity"]["issue_id"], row["state_id"],
                   timestamp(row["start"], "span start").astimezone(timezone.utc).isoformat()]
            row["id"] = "derived:" + hashlib.sha256(fingerprint(key).encode()).hexdigest()
        if row["id"] in unique and row != unique[row["id"]]:
            raise ExportError("Conflicting duplicate MCP interval")
        unique[row["id"]] = row
    if rows and timestamp(through, "observed_through") < observed:
        for row in unique.values():
            if row["end"] is None:
                row["end"] = through
                row["end_bounded"] = True
    return result, list(unique.values())


def normalize_export(data):
    """Return schema v1; missing evidence downgrades coverage, conflicts raise."""
    object_value(data, "export")
    if "schema_version" in data:
        raise ExportError("Expected export_version 1. Use flow_metrics.py for normalized history.")
    mcp = data.get("source_transport") == "mcp"
    if not mcp and (data.get("source_transport", "native") != "native" or "stateHistory" in data):
        raise ExportError("Observed stateHistory requires source_transport=mcp")
    if mcp:
        result, observations = mcp_export(data)
        result["history"]["gaps"].append(gap("pagination_unverifiable"))
    else:
        result = metadata(data)
    pages = data.get("pages", [])
    if not isinstance(pages, list):
        raise ExportError("pages must be an array")
    history = result["history"]
    requested = history["coverage"]
    if requested == "unavailable":
        if pages:
            raise ExportError("unavailable history cannot include pages")
        if not mcp:
            history["method"] = "unavailable"
        history["gaps"].append(gap("history_unavailable"))
    else:
        if mcp:
            intervals, proof, gaps = observations, False, []
        else:
            builder = jira_intervals if result["identity"]["system"] == "jira" else linear_intervals
            intervals, proof, gaps = builder(pages, result)
        intervals, interval_gaps = validate_intervals(intervals, result)
        history["pagination_complete"] = proof
        history["gaps"].extend(gaps + interval_gaps)
        if requested == "partial":
            history["gaps"].append(gap("source_declares_partial_coverage"))
        if timestamp(history["covered_from"], "coverage start") != timestamp(result["created_at"], "creation"):
            history["gaps"].append(gap("declared_history_excludes_creation", result["created_at"], history["covered_from"]))
        if timestamp(history["covered_until"], "coverage end") != timestamp(result["snapshot"]["observed_at"], "observed_at"):
            history["gaps"].append(gap("history_not_current", history["covered_until"], result["snapshot"]["observed_at"]))
        if intervals:
            first, last = intervals[0], intervals[-1]
            if timestamp(first["start"], "first start") > timestamp(result["created_at"], "creation"):
                history["gaps"].append(gap("uncaptured_initial_state", result["created_at"], first["start"]))
            if last["end"] is not None:
                history["gaps"].append(gap("current_state_start_not_proven", last["end"], result["snapshot"]["observed_at"]))
            elif last["state_id"] != result["snapshot"]["status_id"]:
                raise ExportError("open history interval disagrees with snapshot status")
            history["covered_from"] = first["start"]
            history["covered_until"] = last["end"] or result["snapshot"]["observed_at"]
            history["coverage"] = "complete" if proof and not history["gaps"] and requested == "complete" else "partial"
        else:
            history.update(coverage="unavailable", covered_from=None, covered_until=None)
            history["gaps"].append(gap("no_proven_status_intervals"))
        result["status_intervals"] = intervals
    history["gaps"] = list({fingerprint(item): item for item in history["gaps"]}.values())
    if "blocked_intervals" in data:
        if not isinstance(data["blocked_intervals"], list):
            raise ExportError("blocked_intervals must be an array")
        result["blocked_intervals"], _ = validate_intervals(data["blocked_intervals"], result, blocked=True)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="Export JSON path, or - for stdin")
    parser.add_argument("--output", default="-", help="Normalized JSON path; default stdout")
    args = parser.parse_args(argv)
    try:
        if args.input != "-" and args.output != "-" and Path(args.input).resolve() == Path(args.output).resolve():
            raise ExportError("output must not overwrite the source export")
        if args.input == "-":
            data = json.load(sys.stdin)
        else:
            with open(args.input, encoding="utf-8") as handle:
                data = json.load(handle)
        output = json.dumps(normalize_export(data), ensure_ascii=False, indent=2) + "\n"
        if args.output == "-":
            sys.stdout.write(output)
        else:
            path = Path(args.output)
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
                temp_path = Path(handle.name)
                handle.write(output)
            try:
                os.replace(temp_path, path)
            finally:
                temp_path.unlink(missing_ok=True)
        return 0
    except (ExportError, OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
