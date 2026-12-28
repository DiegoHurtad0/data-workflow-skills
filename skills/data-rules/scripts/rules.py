"""Read or append one project policy decision on a work branch. Python 3.10+."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unicodedata

sys.dont_write_bytecode = True
import guard

FIELDS = {"id", "action", "replaces", "rule", "evidence", "approved_at"}
BASE = "1"


def field(text):
    if not isinstance(text, str) or not text.strip() or text != text.strip() or len(text) > 450:
        raise ValueError("Use short single-line values")
    if any(unicodedata.category(c).startswith("C") for c in text):
        raise ValueError("Unsupported control characters")


def apply_decision(active, event, seen):
    if not isinstance(event, dict) or set(event) != FIELDS:
        raise ValueError("Expected fields " + ", ".join(sorted(FIELDS)))
    for key in FIELDS - {"replaces"}:
        field(event[key])
    if not re.fullmatch(r"P-[A-Z0-9][A-Z0-9-]{1,50}", event["id"]) or event["id"] in seen:
        raise ValueError("Expected a new project ID starting with P-")
    when = event["approved_at"]
    if "T" not in when or datetime.fromisoformat(when.replace("Z", "+00:00")).utcoffset() is None:
        raise ValueError("Approval time requires timezone")
    action, old = event["action"], event["replaces"]
    if action == "add":
        if old is not None:
            raise ValueError("An addition has no previous rule")
    elif action in {"replace", "retire"}:
        if not isinstance(old, str) or old not in active:
            raise ValueError("Only active project entries may be superseded")
        del active[old]
    else:
        raise ValueError("Unknown action")
    if action != "retire":
        def key(text):
            return " ".join(unicodedata.normalize("NFKC", text).casefold().split())
        if any(key(row["rule"]) == key(event["rule"]) for row in active.values()):
            raise ValueError("Already active. Reuse the existing ID")
        active[event["id"]] = event
    seen[event["id"]] = event


def read_file(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 32768:
        raise ValueError("Unsafe or oversized policy input")
    def unique(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError("Repeated key")
        return dict(pairs)
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def read(folder):
    history, active = {}, {}
    if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
        raise ValueError("Unsafe rules directory")
    if folder.exists():
        for file in sorted(folder.iterdir()):
            if file.name.startswith(".pending-"):
                continue
            if file.name != f"rule-{len(history)+1:08d}.json":
                raise ValueError("Unexpected file or missing revision in the project rule sequence")
            apply_decision(active, read_file(file), history)
    return history, active


def save(folder, event, expected, apply):
    history, active = read(folder)
    if event in history.values():
        return "unchanged"
    if expected != len(history):
        raise ValueError("Revision changed. Read the rules again")
    apply_decision(active, event, history)
    if not apply:
        return "preview"
    guard.branch()
    folder.mkdir(exist_ok=True)
    target = folder / f"rule-{expected+1:08d}.json"
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".pending-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            json.dump(event, out, indent=2, ensure_ascii=False, sort_keys=True)
            out.write("\n")
            out.flush()
            os.fsync(out.fileno())
        os.link(tmp, target)
    finally:
        os.unlink(tmp)
    if read_file(target) != event or read(folder)[0].get(event["id"]) != event:
        raise ValueError("Uncertain write. Inspect the ledger before retrying")
    return "verified-local"


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--event", type=Path)
    cli.add_argument("--expected", type=int)
    cli.add_argument("--apply", action="store_true")
    a = cli.parse_args()
    if (a.event is None) != (a.expected is None) or (a.apply and a.event is None):
        cli.error("Supply both --event and --expected for updates")
    root = Path(guard.git("rev-parse", "--show-toplevel")).resolve()
    if root != Path.cwd().resolve():
        raise ValueError("Run at the authorized project root")
    folder = root / ".agent-rules"
    status = save(folder, read_file(a.event), a.expected, a.apply) if a.event else "read"
    history, active = read(folder)
    print(json.dumps(dict(status=status, base=BASE, revision=len(history),
                          active_project_rules=list(active.values())), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc) if type(exc) is ValueError else "Check directory, input or competing writer. Reread before retry.")
