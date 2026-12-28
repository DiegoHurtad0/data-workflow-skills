"""Offline single-project observation history. Uses immutable local revisions."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import re
import tempfile

FIELDS = {"id", "project", "observed_at", "status", "source", "change", "next"}
KINDS = {"verified", "reported", "proposed", "contradicted", "unresolved"}


def validate(event):
    if not isinstance(event, dict) or set(event) != FIELDS:
        raise ValueError("Expected exactly: " + ", ".join(sorted(FIELDS)))
    for field, val in event.items():
        if not isinstance(val, str) or not val.strip() or len(val) > 600 or any(ord(ch) < 32 for ch in val):
            raise ValueError("Use short nonempty single-line fields")
    if event["status"] not in KINDS:
        raise ValueError("Unknown observation status")
    for field in ("project", "id"):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,90}", event[field]):
            raise ValueError("Use a stable alphanumeric project and event ID")
    if datetime.fromisoformat(event["observed_at"].replace("Z", "+00:00")).utcoffset() is None:
        raise ValueError("Timestamp requires timezone")


def location(directory):
    root = Path(directory).expanduser()
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Supply an existing private project directory")
    root = root.resolve()
    if root in {Path(root.anchor), Path.home().resolve()} or Path(__file__).resolve().is_relative_to(root):
        raise ValueError("Select a separate project directory")
    if any((p/".git").exists() or (p/".git").is_symlink() for p in (root, *root.parents)):
        raise ValueError("Keep local observations outside any Git checkout")
    return root


def history(directory):
    root = location(directory)
    rows, seen = [], set()
    for n, path in enumerate(sorted(root.glob("observation-*.json")), 1):
        if path.name != f"observation-{n:08d}.json" or path.is_symlink() or not path.is_file():
            raise ValueError("Invalid sequence or unsafe observation path")
        event = json.loads(path.read_text(encoding="utf-8"))
        validate(event)
        if event["id"] in seen or (rows and rows[0]["project"] != event["project"]):
            raise ValueError("Duplicate ID or mixed project history")
        seen.add(event["id"])
        rows.append(event)
    return rows


def record(directory, event, expected, apply=False):
    validate(event)
    root = location(directory)
    rows = history(root)
    if rows and rows[0]["project"] != event["project"]:
        raise ValueError("Different project")
    for n, old in enumerate(rows, 1):
        if event["id"] == old["id"]:
            if event != old:
                raise ValueError("ID conflict. Reread before correcting with a new ID")
            return {"result": "unchanged", "revision": n, "latest": len(rows)}
    if expected != len(rows):
        raise ValueError("Stale revision. Reconcile before writing")
    n = expected + 1
    if not apply:
        return {"result": "preview", "proposed_revision": n}
    target = root / f"observation-{n:08d}.json"
    # Link a fully flushed file into a new slot. A racing writer cannot replace it.
    fd, tmp = tempfile.mkstemp(prefix=".pending-", dir=root)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            json.dump(event, out, indent=2, sort_keys=True)
            out.flush()
            os.fsync(out.fileno())
        os.link(tmp, target)
    finally:
        os.unlink(tmp)
    if history(root)[n-1] != event:
        raise RuntimeError("Uncertain write. Inspect before retrying")
    return {"result": "verified", "revision": n}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("--event", type=Path)
    p.add_argument("--expected", type=int)
    p.add_argument("--apply", action="store_true")
    a = p.parse_args()
    if not a.event:
        if a.apply or a.expected is not None:
            p.error("An event is required for an update")
        rows = history(a.directory)
        print(json.dumps({"revision":len(rows), "latest":rows[-1] if rows else None}, indent=2))
    else:
        if a.expected is None or a.event.is_symlink() or not a.event.is_file():
            p.error("Supply a regular event file and expected revision")
        print(json.dumps(record(a.directory, json.loads(a.event.read_text(encoding="utf-8")), a.expected, a.apply)))
