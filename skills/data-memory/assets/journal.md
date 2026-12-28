# Optional local project history

Use only when a private local directory is the agreed location for project observations and no other project log exists. This helper never connects to GitHub, Teams, a tracker or a database. It stores plain JSON and does not redact text. Protect the folder and check the event contents. Use abstract references, never raw rows, emails or credentials. Store the candidate file outside all Git working trees.

A synthetic event file could contain the following fields.

```json
{
  "project": "example-project",
  "id": "map-001",
  "observed_at": "2026-12-27T10:00:00-06:00",
  "status": "verified",
  "source": "synthetic revision A / tests/test_window.py",
  "change": "Located the cutoff test. The final join remains unchecked.",
  "next": "Reviewer checks whether the final join is in scope."
}
```

Run with Python 3.10+ from the skill directory. Set LOG to a separate existing private directory per project. Set EVENT to the reviewed candidate file. The first command reads the latest observation. The second previews an update from revision zero. The last writes only with authorization.

```bash
python3 scripts/journal.py "$LOG"
python3 scripts/journal.py "$LOG" --event "$EVENT" --expected 0
python3 scripts/journal.py "$LOG" --event "$EVENT" --expected 0 --apply
```

Use the actual latest revision when resuming. One new numbered file per new event. Identical replay returns unchanged. A changed event with the same ID or a different project is rejected. To correct an earlier observation, make a new event referencing its ID. Use verified, reported, proposed, contradicted or unresolved as the status.

The directory must use a local filesystem that supports hard links. Do not use this script on Workspace Files, cloud sync folders, network shares or object stores. This is a local compare-and-create check, with no distributed lock or cross-device sync. When an operation fails, read the latest record before retrying. In Genie Code use an approved project map or the team's current record service. Without a shared store, transfer only a minimal approved summary.
