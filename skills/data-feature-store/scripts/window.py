"""Small offline reference for a versioned rolling feature. Python 3.10+."""
import argparse
from datetime import datetime, timezone, timedelta
import json
from pathlib import Path
import re
import sys


def instant(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-]\d\d:\d\d)", value
    ):
        raise ValueError("A timestamp with an explicit offset is required")
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def entity(value):
    if not isinstance(value, str) or not value.strip() or value.strip() != value:
        raise ValueError("An exact nonempty string ID is required")
    return value


def fields(record, names):
    if not isinstance(record, dict) or set(record) != set(names.split()):
        raise ValueError("Unexpected input schema")


def build(data):
    """Reconstruct visible versions, resolve retractions, then aggregate each window."""
    fields(data, "hours cuts events")
    hours = data["hours"]
    if type(hours) is not int or hours <= 0:
        raise ValueError("Expected a positive whole number of hours")
    span = timedelta(hours=hours)
    if not isinstance(data["cuts"], list) or not data["cuts"] or not isinstance(data["events"], list):
        raise ValueError("Supply a prediction population and an event list")
    versions = {}
    for e in data["events"]:
        fields(e, "entity event effective usable units")
        key = (entity(e["entity"]), entity(e["event"]))
        usable, effective = instant(e["usable"]), instant(e["effective"])
        units = e["units"]
        # This fixture reserves null for an explicit retraction, never an unknown value.
        if units is not None and type(units) is not int:
            raise ValueError("Expected integer units or an explicit retraction")
        history = versions.setdefault(key, {})
        if usable in history and history[usable] != (effective, units):
            raise ValueError("Conflicting versions at the same usable time")
        history[usable] = (effective, units)
    rows = {}
    for c in data["cuts"]:
        fields(c, "id entity at")
        row_id, who, at = entity(c["id"]), entity(c["entity"]), instant(c["at"])
        if row_id in rows:
            raise ValueError("Repeated prediction ID")
        values = []
        for (owner, _), history in versions.items():
            if owner != who:
                continue
            visible = max((t for t in history if t <= at), default=None)
            if visible is None:
                continue
            effective, units = history[visible]
            if units is not None and at - span <= effective < at:
                values.append(units)
        rows[row_id] = dict(id=row_id, entity=who, at=at.isoformat(), count=len(values),
                            units=sum(values) if values else None)
    return [rows[key] for key in sorted(rows)]


def example():
    def hourly(hour):
        return f"2026-01-01T{hour:02d}:00:00Z"

    return dict(hours=2,
                cuts=[dict(id=f"p{h}", entity="A", at=hourly(h)) for h in (10, 11, 12)],
                events=[dict(entity="A", event="a", effective=hourly(9), usable=hourly(9), units=7),
                        dict(entity="A", event="a", effective=hourly(9), usable=hourly(11), units=9),
                        dict(entity="A", event="b", effective=hourly(10), usable=hourly(10), units=0),
                        dict(entity="A", event="b", effective=hourly(10), usable=hourly(12), units=None)])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group(required=True)
    group.add_argument("--demo", action="store_true")
    group.add_argument("--fixture", type=Path, help="Small synthetic JSON only")
    a = cli.parse_args()
    try:
        if a.fixture and (a.fixture.is_symlink() or not a.fixture.is_file()):
            raise ValueError("Invalid fixture")
        payload = example() if a.demo else json.loads(a.fixture.read_text(encoding="utf-8"))
        print(json.dumps(build(payload), indent=2))
    except (ValueError, OSError, OverflowError):
        sys.exit("Invalid fixture, ID, timestamp or conflicting versions. Check the contract.")
