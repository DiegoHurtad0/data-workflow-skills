"""Small, offline QA references. No database connection, execution of project code or writes."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
import json
from math import isfinite
from pathlib import Path
import sys
import unicodedata


def require(ok, message):
    if not ok:
        raise ValueError(message)


def text(value):
    require(isinstance(value, str) and value.strip() and value == value.strip(), "Expected nonblank text")
    return value


def fields(row, names):
    require(isinstance(row, dict) and set(row) == set(names.split()), f"Expected exactly {names}")


def rows(value, empty=False):
    require(isinstance(value, list) and (empty or value), "Expected a nonempty list unless explicitly optional")
    return value


def instant(value):
    raw = text(value)
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    t = datetime.fromisoformat(raw)
    require(t.utcoffset() is not None, "Timezone required")
    return t.astimezone(timezone.utc)


def number(value):
    require(type(value) in (int, float) and isfinite(value), "Expected a finite numeric value")
    return value


def scalar(value):
    if value is not None and type(value) not in (bool, str):
        number(value)
    return value


def ids(values):
    entries = [text(i) for i in rows(values)]
    require(len(entries) == len(set(entries)), "Duplicate ID")
    return set(entries)


def summary(errors, n):
    return {"status": "FAIL" if errors else "PASS", "checked": n, "counts": dict(sorted(errors.items()))}


def lookup(data):
    """Reference for last effective, then last available version. Inclusive UTC edges."""
    fields(data, "lookback_seconds features predictions")
    seconds = data["lookback_seconds"]
    require(seconds is None or (type(seconds) is int and seconds >= 0), "Invalid lookback")
    age = None if seconds is None else timedelta(seconds=seconds)
    by_key = defaultdict(list)
    keys, versions, requests = set(), set(), set()
    for row in rows(data["features"], empty=True):
        fields(row, "entity id effective available value")
        key, version = text(row["entity"]), text(row["id"])
        event, known = instant(row["effective"]), instant(row["available"])
        require((key, event, known) not in keys, "Ambiguous feature tie needs a contract")
        require(version not in versions, "Feature version IDs must be globally unique in this fixture")
        keys.add((key, event, known))
        versions.add(version)
        by_key[key].append((event, known, version, scalar(row["value"])))
    errors = Counter()
    matched = 0
    for p in rows(data["predictions"]):
        fields(p, "id entity at observed_id observed_value")
        rid, key, at = text(p["id"]), text(p["entity"]), instant(p["at"])
        require(rid not in requests, "Duplicate prediction ID")
        requests.add(rid)
        valid = [r for r in by_key[key] if r[0] <= at and r[1] <= at and (age is None or at-r[0] <= age)]
        winner = max(valid, key=lambda r: r[:2]) if valid else None
        expected_id, expected_value = (winner[2], winner[3]) if winner else (None, None)
        matched += int(winner is not None)
        actual_id, value = p["observed_id"], scalar(p["observed_value"])
        if actual_id is not None:
            text(actual_id)
        if expected_id != actual_id:
            errors["wrong_version_or_presence"] += 1
        if type(value) is not type(expected_value) or value != expected_value:
            errors["wrong_value_or_type"] += 1
    return {**summary(errors, len(requests)), "expected_matches": matched}


def split(data):
    """Single chronological fold. Train observations strictly precede validation."""
    fields(data, "fit_at unseen_entities train validation")
    cutoff = instant(data["fit_at"])
    require(type(data["unseen_entities"]) is bool, "unseen_entities must be Boolean")
    errors = Counter()
    train_entities, seen = set(), set()
    for part in ("train", "validation"):
        for row in rows(data[part]):
            fields(row, "id entity at features_at label_at" if part == "train" else "id entity at features_at")
            key, entity = text(row["id"]), text(row["entity"])
            require(key not in seen, "Repeated sample ID across or within splits")
            seen.add(key)
            at, feature_time = instant(row["at"]), instant(row["features_at"])
            if feature_time > at:
                errors["feature_not_available"] += 1
            if part == "train":
                train_entities.add(entity)
                if at >= cutoff:
                    errors["train_at_or_after_fit"] += 1
                if instant(row["label_at"]) > cutoff:
                    errors["immature_training_label"] += 1
            else:
                if at < cutoff:
                    errors["validation_before_fit"] += 1
                if data["unseen_entities"] and entity in train_entities:
                    errors["entity_overlap"] += 1
    return summary(errors, len(seen))


def forecast(data):
    """Descriptive pairwise forecast errors on a complete declared cohort."""
    fields(data, "expected_ids points")
    universe = ids(data["expected_ids"])
    groups = defaultdict(list)
    horizons = defaultdict(list)
    seen = set()
    for p in rows(data["points"]):
        fields(p, "id horizon segment actual baseline candidate")
        pid = text(p["id"])
        require(pid not in seen and pid in universe, "Unexpected or duplicated point")
        seen.add(pid)
        h, s = text(p["horizon"]), text(p["segment"])
        y = number(p["actual"])
        pair = (number(p["baseline"])-y, number(p["candidate"])-y)
        groups[(h, s)].append(pair)
        groups[(None, None)].append(pair)
        horizons[h].append(pair)
    require(seen == universe, "Missing forecast points")

    def describe(horizon, pairs):
        n = len(pairs)
        rec = {"horizon": horizon, "n": n}
        for i, key in enumerate(("baseline", "candidate")):
            rec[key + "_mae"] = number(sum(abs(r[i]) for r in pairs) / n)
            rec[key + "_bias"] = number(sum(r[i] for r in pairs) / n)
        return rec

    return {"status": "DESCRIPTIVE",
            "by_slice": [dict(describe(h, pairs), segment=s) for (h, s), pairs in groups.items()],
            "by_horizon": [describe(h, pairs) for h, pairs in horizons.items()]}


def unique_pairs(pairs):
    out = {}
    for k, value in pairs:
        require(k not in out, "Repeated JSON field")
        out[k] = value
    return out


def meaningful(v):
    if not isinstance(v, str) or v != v.strip():
        return False
    plain = unicodedata.normalize("NFKC", v).casefold()
    plain = "".join(c for c in plain if unicodedata.category(c) != "Cf")
    token = " ".join("".join(c if c.isalnum() else " " for c in plain).split())
    return token not in {
        "", "n a", "na", "n d", "unknown", "pending", "tbd", "none", "null", "unverified",
        "not run", "not tested", "no evidence", "not inspected", "not available", "not verified",
        "pendiente", "sin evidencia", "sin verificar", "por confirmar", "no verificado",
        "no ejecutado", "no ejecutada", "no disponible", "desconocido", "sin datos",
    }


def parity(data):
    """Compare already aligned reference and served values, without exposing rows."""
    fields(data, "expected_ids pairs")
    cohort = ids(data["expected_ids"])
    seen, errors, gaps = set(), Counter(), Counter()
    comparable = 0
    for pair in rows(data["pairs"]):
        fields(pair, "id reference served")
        pid = text(pair["id"])
        require(pid in cohort and pid not in seen, "Invalid pair ID")
        seen.add(pid)
        ref, live = pair["reference"], pair["served"]
        for item in (ref, live):
            fields(item, "entity feature definition published_version request_at present value")
            for k in ("entity", "feature", "definition", "published_version"):
                require(meaningful(item[k]), "Missing alignment key")
            require(type(item["present"]) is bool, "Presence flag must be Boolean")
            require(item["present"] or item["value"] is None, "Compare before imputation")
            scalar(item["value"])
        if any(ref[k] != live[k] for k in ("entity", "feature", "definition", "published_version")) or (
                instant(ref["request_at"]) != instant(live["request_at"])):
            gaps["unaligned_pair"] += 1
            continue
        comparable += 1
        if ref["present"] != live["present"]:
            errors["presence_mismatch"] += 1
        elif type(ref["value"]) is not type(live["value"]) or ref["value"] != live["value"]:
            errors["value_or_type_mismatch"] += 1
    if seen != cohort:
        gaps["missing_pairs"] = len(cohort - seen)
    return {"status":"FAIL" if errors else "BLOCKED" if gaps else "PASS",
            "checked":comparable, "expected":len(cohort), "counts":dict(errors), "gaps":dict(gaps)}


def gate(plan, report):
    """Evaluate a declared contract. No authentication or verification of linked evidence."""
    fields(plan, "agreement revision candidate snapshot required")
    fields(report, "agreement revision candidate snapshot checks risks")
    identity = ("agreement", "revision", "candidate", "snapshot")
    require(all(meaningful(plan[k]) for k in identity), "Plan needs an explicit identity")
    require(isinstance(plan["required"], dict) and plan["required"], "No required checks")
    levels = {"static", "synthetic", "runtime", "operational"}
    for k, level in plan["required"].items():
        require(meaningful(k) and level in levels, "Bad check ID or level")
    agreed = plan["required"]
    if any(plan[k] != report[k] for k in identity):
        return {"status": "BLOCKED", "reason": "identity_mismatch", "passed": 0, "required": len(agreed)}
    failed, blocked, accepted, passed = [], [], [], []
    seen = set()
    for row in rows(report["checks"], empty=True):
        fields(row, "id status level expected observed evidence inspected")
        key = text(row["id"])
        require(key in agreed and key not in seen, "Unplanned or duplicate check")
        seen.add(key)
        status = row["status"]
        require(status in ("PASS", "FAIL", "NOT_RUN", "BLOCKED", "NA"), "Unknown check outcome")
        require(type(row["inspected"]) is bool, "Inspected flag must be Boolean")
        require(row["level"] in levels, "Unknown evidence level")
        complete = row["inspected"] and all(meaningful(row[f]) for f in ("expected", "observed", "evidence"))
        if status == "FAIL" and complete and row["level"] == agreed[key]:
            failed.append(key)
        elif status == "PASS" and complete and row["level"] == agreed[key]:
            passed.append(key)
        else:
            blocked.append(key)
    blocked.extend(sorted(set(agreed)-seen))
    for risk in rows(report["risks"], empty=True):
        fields(risk, "id severity state evidence owner condition acceptance")
        key = text(risk["id"])
        require(key not in seen, "Reused finding ID")
        seen.add(key)
        severity, state = risk["severity"], risk["state"]
        require(severity in ("P0", "P1", "P2", "P3"), "Unknown severity")
        require(state in ("confirmed", "unresolved", "accepted"), "Unknown risk state")
        if not meaningful(risk["evidence"]) or state == "unresolved":
            blocked.append(key)
        elif severity in ("P0", "P1"):
            failed.append(key)
        elif state == "accepted" and all(meaningful(risk[n]) for n in ("owner", "condition", "acceptance")):
            accepted.append(key)
        else:
            blocked.append(key)
    result = ("FAIL" if failed else "BLOCKED" if blocked else
              "PASS_WITH_CONDITIONS" if accepted else "PASS_SCOPED")
    return {"status": result, "passed": len(passed), "required": len(agreed),
            "failed": failed, "blocked": blocked, "accepted": accepted}


def read_json(path):
    require(not path.is_symlink() and path.is_file() and path.stat().st_size <= 1_000_000, "Use a small regular local file")
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_pairs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["lookup", "split", "forecast", "parity", "gate"])
    parser.add_argument("data", type=Path)
    parser.add_argument("--plan", type=Path)
    args = parser.parse_args()
    try:
        require((args.mode == "gate") == (args.plan is not None), "Supply --plan only for gate")
        data = read_json(args.data)
        if args.mode == "gate":
            result = gate(read_json(args.plan), data)
        else:
            result = {"lookup":lookup, "split":split, "forecast":forecast, "parity":parity}[args.mode](data)
    except (ValueError, OSError, TypeError, OverflowError, RecursionError) as exc:
        result = {"status":"BLOCKED", "reason":"invalid or ambiguous input", "exception":type(exc).__name__}
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return {"FAIL":1, "BLOCKED":2, "PASS_WITH_CONDITIONS":3}.get(result["status"], 0)


if __name__ == "__main__":
    sys.exit(main())
