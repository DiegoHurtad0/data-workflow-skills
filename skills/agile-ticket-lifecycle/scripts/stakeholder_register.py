"""Local v1 stakeholder journal. A validated head commits a hash-linked JSONL prefix."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys

from local_io import atomic_text, locked
from operation_log import digest
from stakeholder_model import check, clean, fields, integer
from stakeholder_reconcile import empty, fold, normalize

LOG = "events.jsonl"
HEAD = "head.json"
GENESIS = dict(version=1, revision=0, last=None)
SYNC = "unknown"


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False) + "\n"


def decode(text):
    def strict(pairs):
        check(len(pairs) == len(dict(pairs)), "Duplicate JSON key")
        return dict(pairs)
    return json.loads(text, object_pairs_hook=strict)


def _outside_source(root):
    return not any((p / ".git").exists() or (p / "SKILL.md").exists()
                   or (p / "skills/agile-ticket-lifecycle/SKILL.md").exists()
                   for p in (root, *root.parents))


def _private(path, directory=False):
    mode = path.lstat()
    check(not path.is_symlink() and (path.is_dir() if directory else path.is_file())
          and not mode.st_mode & 0o077 and mode.st_uid == os.getuid()
          and (directory or mode.st_nlink == 1), "Unsafe file type, permissions or ownership")


def location(path):
    check(os.name == "posix", "Local permissions cannot be verified on this platform")
    root = Path(path).absolute()
    check(root.resolve(strict=True) == root and _outside_source(root), "Unsafe register location")
    _private(root, directory=True)
    for p in root.iterdir():
        check(p.name in (LOG, HEAD, ".lock") or p.name.startswith(("quarantine-", ".head.json.",
              ".events.jsonl.")), "Use a dedicated directory")
        try:
            _private(p)
        except FileNotFoundError as exc:
            # Another writer may have promoted a temporary file or released
            # the lock after enumeration. Reject this snapshot before writing.
            if p.name == ".lock" or p.name.startswith((".head.json.", ".events.jsonl.")):
                raise ValueError("Register changed during inspection. Reread before retrying") from exc
            raise
    return root


def _write(root, name, text):
    atomic_text(root / name, text)
    descriptor = os.open(root, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _head(root):
    path = root / HEAD
    if not path.exists():
        check(not (root / LOG).exists(), "Missing head")
        return GENESIS
    raw = path.read_bytes()
    wrapper = decode(raw)
    fields(wrapper, "head checksum")
    head = wrapper["head"]
    fields(head, "version revision last")
    check(encode(wrapper).encode() == raw and digest(head) == wrapper["checksum"]
          and integer(head["version"]) == 1, "Corrupt head")
    if integer(head["revision"]) == 0:
        check(head == GENESIS)
    else:
        check(head["last"]["revision"] == head["revision"])
    return head


def _commit(root, head):
    _write(root, HEAD, encode(dict(head=head, checksum=digest(head))))


def _lines(root):
    path = root / LOG
    raw = path.read_bytes() if path.exists() else b""
    return raw.splitlines(keepends=True)


def replay(lines):
    state, previous = empty(), None
    for i, line in enumerate(lines, 1):
        event = decode(line)
        fields(event, "revision previous operation_id attempt_id batch content_hash checksum")
        check(encode(event).encode() == line, "Truncated or noncanonical log")
        checksum = event.pop("checksum")
        check(digest(event) == checksum and integer(event["revision"]) == i
              and event["previous"] == previous, "Corrupt event chain")
        data = normalize(event["batch"])
        check(data == event["batch"] and digest(data) == event["content_hash"])
        fold(state, data, event["operation_id"], event["attempt_id"])
        previous = checksum
    return state


def _load(root):
    head, lines = _head(root), _lines(root)
    check(len(lines) == head["revision"] and
          (not lines or lines[-1] == encode(head["last"]).encode()), "Head mismatch. Inspect recovery")
    return replay(lines), head, lines


def read(path):
    return _load(location(path))[0]


def append(path, batch, *, operation, attempt, expected, reviewed):
    check(reviewed is True, "Private storage review required. Synchronization is unknown")
    root = location(path)
    with locked(root / ".lock"):
        state, head, lines = _load(root)
        data = normalize(batch)
        content = digest(data)
        previous = state["operations"].get(clean(operation))
        check(state["attempts"].get(clean(attempt), operation) == operation, "Reused attempt")
        if previous:
            check(previous["content_hash"] == content, "Operation content changed")
            return dict(replayed=True, operation_id=operation, attempt_id=attempt, **previous,
                        head_revision=state["revision"], sync_status=SYNC)
        check(integer(expected) == state["revision"], "Stale register revision")
        fold(state, data, operation, attempt)
        event = dict(revision=state["revision"], previous=head["last"]["checksum"] if lines else None,
                     operation_id=operation, attempt_id=attempt, content_hash=content, batch=data)
        event["checksum"] = digest(event)
        if not (root / HEAD).exists():
            _commit(root, GENESIS)
        _write(root, LOG, b"".join(lines).decode() + encode(event))
        _commit(root, dict(version=1, revision=state["revision"], last=event))
        return dict(replayed=False, operation_id=operation, attempt_id=attempt,
                    **state["operations"][operation], head_revision=state["revision"], sync_status=SYNC)


def recover(path, *, reviewed):
    """Allow only a prefix of the committed final line or ONE valid uncommitted successor."""
    check(reviewed is True, "Storage review required")
    root = location(path)
    with locked(root / ".lock"):
        head, lines = _head(root), _lines(root)
        n = head["revision"]
        check(max(0, n-1) <= len(lines) <= n+1, "Unexpected number of damaged rows")
        final = encode(head["last"]).encode() if n else b""
        corrected = lines[:max(0, n-1)] + ([final] if n else [])
        replay(corrected)
        if len(lines) == n+1:
            check(lines[:n] == corrected, "Invalid earlier rows")
            replay(lines)
        elif len(lines) == n and n:
            check(final.startswith(lines[-1]), "Final row is not a prefix")
        if corrected == lines:
            return dict(recovered=False, revision=n)
        # Preserve bytes without decoding a possibly split UTF-8 codepoint.
        import hashlib
        raw = b"".join(lines)
        archive = root / ("quarantine-" + hashlib.sha256(raw).hexdigest())
        if archive.exists():
            check(archive.read_bytes() == raw)
        else:
            with os.fdopen(os.open(archive, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as handle:
                handle.write(raw)
                handle.flush()
                os.fsync(handle.fileno())
        _write(root, LOG, b"".join(corrected).decode())
        return dict(recovered=True, revision=n, archive=archive.name)


def main():
    from stakeholder_views import build, markdown

    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for cmd in ("append", "recover", "views", "preview"):
        p = sub.add_parser(cmd)
        if cmd == "preview":
            p.add_argument("batches", type=Path, help="Array of synthetic operation envelopes")
        else:
            p.add_argument("directory", type=Path)
        if cmd in ("append", "recover"):
            p.add_argument("--storage-reviewed", action="store_true", required=True)
        if cmd == "append":
            p.add_argument("batch", type=Path)
            p.add_argument("--operation", required=True)
            p.add_argument("--attempt", required=True)
            p.add_argument("--expected", type=int, required=True)
        if cmd in ("views", "preview"):
            for field in ("me", "as-of", "timezone", "stale-days"):
                p.add_argument("--"+field, type=int if field == "stale-days" else str, required=True)
            p.add_argument("--since", type=int, default=0)
            p.add_argument("--ticket", action="append", type=Path, default=[])
            p.add_argument("--linear-draft-workspace")
            p.add_argument("--format", choices=["markdown", "json", "portfolio", "ecc", "daily"],
                           default="markdown")
    args = parser.parse_args()
    try:
        if args.command == "append":
            result = append(args.directory, decode(args.batch.read_bytes()), operation=args.operation,
                            attempt=args.attempt, expected=args.expected, reviewed=args.storage_reviewed)
        elif args.command == "recover":
            result = recover(args.directory, reviewed=args.storage_reviewed)
        else:
            if args.command == "preview":
                state = empty()
                inputs = decode(args.batches.read_bytes())
                check(isinstance(inputs, list))
                for entry in inputs:
                    fields(entry, "operation attempt batch")
                    fold(state, normalize(entry["batch"]), entry["operation"], entry["attempt"])
            else:
                state = read(args.directory)
            result = build(state, me=args.me, as_of=args.as_of, timezone=args.timezone,
                           stale_days=args.stale_days, since=args.since,
                           tickets=[decode(path.read_bytes()) for path in args.ticket],
                           create_workspace=args.linear_draft_workspace)
            if args.format == "markdown":
                print(markdown(result))
                return 0
            if args.format != "json":
                result = result[args.format]
        print(encode(result), end="")
        return 0
    except (OSError, ValueError, TypeError, LookupError, OverflowError, AttributeError, RecursionError):
        print("Register rejected. Check schema, source evidence, cutoff, private storage, lock and head.",
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
