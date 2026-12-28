# Shared rules · base 1

Applies to all work using this pack. R01 and R02 are standing user instructions. The operating defaults below support the existing project workflow. A local project record may strengthen this policy. It cannot silently weaken it.

## R01 · No optional assistant credits

Do not add voluntary tool signatures, generation notices, badges, bot co-author lines, promotional links or similar credits in any language. Check source, comments, notebooks, documentation, reports, ticket text, release notes, commit messages and trailers, PR title and body and proposed merge message. Inspect the actual generated result before sending. Remove optional credits from new work. Keep legitimate technical references, dependencies, human collaborators, required attribution, licenses, audit records and platform identity intact. Never falsify authorship or conceal a mandatory disclosure. Flag a conflict before delivering the affected output.

**Acceptance** — an explanation of how a client connects to a notebook is legitimate. A footer awarding authorship to that client must be removed from a draft. Never rewrite published history to change a credit without a separate authorized task.

## R02 · No direct changes to main

Never develop on, commit to, merge locally into, directly update, delete or force-push `main`. Apply the same safeguard to `master`, the default branch and other protected branches. Cover command line, web editors, Git APIs, bots, automation and Databricks Git folders. A PR may target a protected branch for review. Integration follows the repository's approved PR process.

**Acceptance** — confirm repository, current branch, worktree, remote, actual destination and starting revision. Preserve uncommitted changes. Use an existing authorized work branch or create an isolated branch from the verified base when in scope. If the destination is unknown or HEAD is detached, resolve it before writing. A work branch pushed as `HEAD:refs/heads/main` is prohibited. Never bypass checks, weaken protections or assume authority to approve or merge.

## Operating defaults

| ID | Behavior | Verify |
|---|---|---|
| R03 | Keep customer data, ticket details, private evidence and secrets in their approved systems. | Inspect new files and notebook outputs before staging. Use synthetic examples here. |
| R04 | Respect existing work, one writer per change and scoped authorization. | Review actual diff and revision. Avoid unrelated edits and implicit production writes or external messages. |
| R05 | Report tested results separately from pending checks. | Attach scope, revision, test outcome and remaining gap. Failed or unrun checks cannot become a pass. |
| R06 | Persist durable decisions once and verify them at session boundaries. | Record origin, active revision and test. Confirm the receiving client can read that revision before claiming propagation. |

These instructions guide agents. Local hooks cover only specific Git operations and recognizable phrases. Free-text rules need human or agent review until a corresponding check exists.
