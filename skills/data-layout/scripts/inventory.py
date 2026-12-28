"""Bounded, read-only inventory. No file contents, subprocesses or network."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import os
import re
import stat

SKIP = {"node_modules", "target", "build", "dist", "vendor", "venv", "env",
        "__pycache__", "secrets", "credentials", "raw", "exports", "datasets",
        "outputs", "data", "pii", "personal_data", "personal-data", "datos_personales", "artifacts", "checkpoints", "logs", "mlruns"}
PRIVATE = re.compile(r"secret|credential|token|passwd|password|private[-_]?key|\.env\b", re.I)
KNOWN = {".py", ".sql", ".scala", ".ipynb", ".r", ".md", ".toml", ".yaml", ".yml", ".sh"}
SPECIAL = {"makefile", "dockerfile", "requirements.txt", "readme", "setup.cfg", "pytest.ini"}


def inspect_tree(root, limit=3000, depth=6):
    root = Path(root)
    if root.is_symlink() or not root.is_dir() or not 1 <= limit <= 20000 or not 1 <= depth <= 12:
        raise ValueError("Use a real directory, limit 1..20000 and depth 1..12")
    root = root.resolve()
    if root in (Path(root.anchor), Path.home().resolve()):
        raise ValueError("Choose one project directory")
    files, skipped, stack = [], Counter(), [(root, 0)]
    seen = 0
    capped = False
    while stack and not capped:
        folder, level = stack.pop()
        try:
            with os.scandir(folder) as listing:
                for item in listing:
                    if seen == limit:
                        capped = True
                        break
                    seen += 1
                    name = item.name.lower()
                    if name in SKIP or PRIVATE.search(name) or (name.startswith(".") and name != ".github"):
                        skipped["excluded"] += 1
                        continue
                    mode = item.stat(follow_symlinks=False).st_mode
                    path = Path(item.path)
                    if stat.S_ISDIR(mode):
                        if level + 1 < depth:
                            stack.append((path, level+1))
                        else:
                            skipped["depth"] += 1
                    elif not stat.S_ISREG(mode):
                        skipped["link_or_special"] += 1
                    elif path.suffix.lower() in KNOWN or name in SPECIAL:
                        files.append(path.relative_to(root).as_posix())
                    else:
                        skipped["other"] += 1
        except OSError:
            skipped["inaccessible"] += 1
    files.sort()
    groups = defaultdict(list)
    for path in files:
        base = Path(path).name.lower()
        if base not in {"__init__.py", "readme.md", "agents.md", "claude.md", "skill.md"}:
            groups[base].append(path)
    return {
        "coverage": "bounded metadata only", "visited": seen, "limit_hit": capped,
        "skipped": dict(skipped), "paths": files,
        "same_name_candidates_only": [v for v in groups.values() if len(v) > 1],
        "test_path_hints": [p for p in files if re.search(r"(^|/)(tests?/|test_|qa/)|_test\.py$", p, re.I)],
        "temporary_name_hints": [p for p in files if re.search(r"(^|[./_-])(copy|final|temp|tmp|backup|scratch)([./_ -]|$)", p, re.I)],
        "limits": "Names can be sensitive. Keep local. Missing names do not establish absence. No semantic duplicate or dependency checks."
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--limit", type=int, default=3000)
    p.add_argument("--depth", type=int, default=6)
    args = p.parse_args()
    print(json.dumps(inspect_tree(args.root, args.limit, args.depth), indent=2))
