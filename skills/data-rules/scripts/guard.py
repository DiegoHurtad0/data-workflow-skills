#!/usr/bin/env python3
"""Opt-in local checks for branch targets and common assistant credit lines."""
import argparse
from pathlib import Path
import re
import subprocess
import sys
import unicodedata

TOOLS = (r"(?:(?:github|microsoft|databricks|openai|anthropic|google|amazon)\s+)?"
         r"(?:claude|genie|cursor|copilot|codex|chatgpt|gemini|windsurf|gpt|devin|"
         r"grok|aider|ai|ia|artificial intelligence|inteligencia artificial)\b")
CREDIT = re.compile(
    r"\b(?:(?:co[- ]?authored[- ]by|authored[- ]by|co[- ]?author|coautor|autor|author)"
    r"|(?:auto[- ]?)?(?:made|generated|created|built|written|implemented|developed|powered|"
    r"assisted|coded|produced|edited|drafted)\s+(?:by|with|using)"
    r"|(?:hech|generad|cread|escrit|implementad|desarrollad|asistid|programad|editad|elaborad|redactad|preparad)"
    r"[oa]s?\s+(?:por|con|usando))\s*[:=-]?\s*"
    r"(?:(?:la ayuda de|ayuda de|the help of|help from|the|an|el|la)\s+)?" + TOOLS, re.I)


def text_check(message):
    normalized = unicodedata.normalize("NFKC", message)
    normalized = "".join(c for c in normalized if unicodedata.category(c) != "Cf")
    normalized = re.sub(r"[\[\]<>]", " ", normalized)
    normalized = re.sub(r"[*`_]", "", normalized)
    normalized = re.sub(r"\s+", " ", normalized)
    if CREDIT.search(normalized):
        raise ValueError("R01: inspect optional tool attribution in the proposed text")


def git(*args):
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL,
                                   encoding="utf-8", errors="strict").rstrip("\n")


def protected():
    names = {"main", "master"}
    # Discover locally recorded default branches without contacting any remote.
    for ref in git("for-each-ref", "--format=%(refname) %(symref)", "refs/remotes/").splitlines():
        source, _, target = ref.partition(" ")
        if source.endswith("/HEAD") and target.startswith(source[:-4]):
            names.add(target[len(source)-4:])
    more = subprocess.run(["git", "config", "--get-all", "dataRules.protected"],
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8")
    if more.returncode not in (0, 1):
        raise ValueError("Cannot determine configured protected branches")
    names.update(line.strip().removeprefix("refs/heads/") for line in more.stdout.splitlines())
    return names


def check_ref(ref, names):
    if not ref.startswith("refs/heads/") or not ref.removeprefix("refs/heads/"):
        raise ValueError("R02: expected a named working branch")
    if ref.removeprefix("refs/heads/").casefold() in {name.casefold() for name in names}:
        raise ValueError("R02: protected branch. Use a working branch and a pull request")


def branch():
    check_ref(git("symbolic-ref", "--quiet", "HEAD"), protected())


def push(lines, names):
    for line in lines:
        parts = line.split()
        if len(parts) != 4 or not parts[2].startswith("refs/"):
            raise ValueError("R02: invalid pre-push input")
        target = parts[2]
        if target.startswith("refs/heads/"):
            check_ref(target, names)


def commit(path):
    branch()
    text_check(Path(path).read_text(encoding="utf-8"))
    staged = git("diff", "--cached", "--no-ext-diff", "--no-textconv",
                 "--no-color", "--unified=0", "--diff-filter=ACMRT", "--")
    for line in staged.splitlines():
        if line.startswith("+") and not line.startswith("+++ "):
            text_check(line[1:])


def hooks(apply):
    """Install reviewed self-contained copies, never change Git config or replace hooks."""
    if git("rev-parse", "--is-inside-work-tree") != "true":
        raise ValueError("A worktree is required")
    configured = subprocess.run(["git", "config", "--get", "core.hooksPath"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if configured.returncode != 1:
        raise ValueError("Review existing hooks configuration manually")
    location = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir")) / "hooks"
    targets = [location / name for name in ("commit-msg", "pre-push")]
    if location.is_symlink() or any(p.is_symlink() or p.exists() for p in targets):
        raise ValueError("Existing or linked hooks. Reconcile manually")
    if not apply:
        print("Preview only. New commit-msg and pre-push hooks in this repository's shared Git directory.")
        return
    content = Path(__file__).read_bytes()
    location.mkdir(exist_ok=True)
    created = []
    try:
        for path in targets:
            with path.open("xb") as out:
                created.append(path)
                out.write(content)
            path.chmod(0o755)
            if path.read_bytes() != content:
                raise ValueError("Check installed files before retrying")
    except BaseException:
        for path in created:
            if not path.is_symlink() and path.is_file() and path.read_bytes() == content:
                path.unlink()
        raise
    print("Installed commit-msg and pre-push for this repository. Verify with a local fixture.")


def main():
    hook = Path(sys.argv[0]).name
    if hook == "commit-msg":
        return commit(sys.argv[1])
    if hook == "pre-push":
        return push(sys.stdin, protected())
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(required=True, dest="cmd")
    commands.add_parser("branch")
    commands.add_parser("text")
    commands.add_parser("pre-push")
    commands.add_parser("target").add_argument("ref")
    commands.add_parser("install").add_argument("--apply", action="store_true")
    a = cli.parse_args()
    if a.cmd == "branch":
        branch()
    elif a.cmd == "text":
        text_check(sys.stdin.read())
    elif a.cmd == "target":
        check_ref(a.ref, protected())
    elif a.cmd == "pre-push":
        push(sys.stdin, protected())
    else:
        hooks(a.apply)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc) if type(exc) is ValueError else "Check failed. Verify repository, branch and inputs.")
