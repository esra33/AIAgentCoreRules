# Backlog progress and decision tracking

The [main backlog](backlog.json) and [à la carte backlog](a-la-carte-backlog.json) remain the sources of truth for scope, priority, dependencies, deliverables, and acceptance. [progress.json](progress.json) is a separate append-only **event history** for execution status and decision outcomes. The [HTML report](Report.html) and generated feature briefs show its current projection.

All 14 items start as `not_started` until an event is recorded. Status events can set `in_progress`, `blocked`, `on_hold`, or `done`. A `done` event requires at least one evidence reference. The tool records actor, UTC recording time, note, evidence, and an event ID. A later event changes the current status without erasing the earlier record.

Decision events record a question, outcome, rationale, actor, and optional evidence. Use a feature ID for a feature decision or `architecture` for a cross-feature decision. To change an outcome, record a new decision with `--supersedes T-0001`; both remain in the history, and the report marks the older one superseded. This records a decision; it does not grant tool permission or substitute for a workflow approval.

Run from the repository root:

```bash
python3 ArchitectureRework/track_progress.py show
python3 ArchitectureRework/track_progress.py status AR-01 in_progress --actor Andrea --note "Starting the first microserver slice"
python3 ArchitectureRework/track_progress.py status AR-01 done --actor Andrea --note "Acceptance checked" --evidence path/to/result.md
python3 ArchitectureRework/track_progress.py decision AR-01 --actor Andrea --question "Which runtime language?" --outcome "C#" --rationale "Reviewability and integration spike" --evidence path/to/decision.md
```

`show --json` returns the current projection and file revision. Mutating commands accept `--expected-revision N` to reject a stale write. Writes take a local file lock and atomically replace `progress.json`. A successful command regenerates the feature briefs and HTML report. The command is a planning helper in Python; it does not decide the implementation language for the future microserver.

The tracker does not enforce feature dependencies, acceptance criteria, or approval gates. The responsible engineer or service must verify those before recording `done` or a decision. The future microserver can use this event contract as a starting point, then adopt or migrate it deliberately.
