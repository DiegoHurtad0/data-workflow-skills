"""Review a single resolved branch update offline. Never stages or pushes."""
from pathlib import Path
import runpy

check_ref = runpy.run_path(str(Path(__file__).resolve().parents[2] / "data-rules/scripts/guard.py"))["check_ref"]


def assess(case):
    local, dest, protected = (case.get(k) for k in ("local", "target", "protected"))
    if (not isinstance(local, str) or not local.strip() or not isinstance(dest, str)
            or not dest.startswith("refs/heads/") or not isinstance(protected, list)):
        return "resolve_ref"
    names = {"main", "master"} | {item.removeprefix("refs/heads/") for item in protected}
    try:
        check_ref("refs/heads/" + local, names)
        check_ref(dest, names)
    except ValueError:
        return "protected"
    if (dest != "refs/heads/" + local or any(c.isspace() or c in ":*?" for c in local)
            or ".." in local or local.startswith("/") or local.endswith("/")):
        return "resolve_ref"
    rev = case.get("expected")
    if (not isinstance(rev, str) or not rev.strip() or any(c.isspace() for c in rev)
            or case.get("remote") != case["expected"]):
        return "refresh_remote"
    if case.get("unrelated") is not False:
        return "isolate_change"
    return "review_diff"
