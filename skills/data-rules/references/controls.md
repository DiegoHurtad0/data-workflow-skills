# Local checks and enforcement boundaries

Run from the authorized target root with the trusted [guard.py](../scripts/guard.py) in a reviewed installation. Python 3.10+ and Git. A draft can be checked on standard input without printing its contents.

```bash
GUARD=.claude/skills/data-rules/scripts/guard.py
python3 "$GUARD" branch
python3 "$GUARD" target refs/heads/work/example
python3 "$GUARD" text < "$DRAFT"
```

Use the real fully qualified destination, not the example. Confirm the remote default and protected branches separately from the actual repository. The local check recognizes main, master, locally recorded remote HEAD branches and names in `git config --get-all dataRules.protected`. An approved administrator can add a local protected name with `git config --local --add dataRules.protected release`. A missing or stale remote HEAD is possible. Never infer that another branch is safe solely from a zero exit.

## Optional Git hooks

```bash
python3 "$GUARD" install
python3 "$GUARD" install --apply
```

Preview first. The second command is only for an authorized installation. It creates executable copies for `commit-msg` and `pre-push` in the repository's common Git directory shared across worktrees. It refuses existing hooks or a custom hooks path. Use the project's own hook manager if one exists. To remove or upgrade, compare installed copies to the original reviewed version, preserve local customizations and change only the matching copies. No automatic refresh.

- The commit hook checks the current branch, message and added staged text lines. The push hook checks every actual destination, including deletions, regardless of source name. It does not audit historical commits or remote PR text. The optional text check flags common English and Spanish assistant credits. The scanner also covers common Spanish variants of optional preparation and writing credits. Review all results, including possible false positives, generated merge text, other languages, split lines, notebook JSON, binary outputs, badges and custom bot names. Keep required credits and genuine contributors.
- Inspect the final commit message after automatic trailers and the rendered PR before publication. If client attribution settings are permitted, disable optional commit and PR credits using the supported client settings. Do not change organization-wide settings or user identity. This kit never changes those settings.
- Local checks can be skipped by clients, remote automation or other Git paths. A server-side GitHub ruleset requiring PRs for protected targets with restricted bypass, deletion and force push is the stronger shared control. Review scope and exemptions with repository owners. This kit does not administer GitHub, CI or client settings.

## References

- [Git hooks and pre-push input](https://git-scm.com/docs/githooks)
- [GitHub rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)
- [Claude Code context and attribution](https://code.claude.com/docs/en/how-claude-code-works), [Cursor rules](https://cursor.com/docs/rules), [Genie Code instructions](https://docs.databricks.com/aws/en/genie-code/instructions)
