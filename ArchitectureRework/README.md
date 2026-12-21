# Architecture rework investigation

The [strategy](Strategy.md) records the agreed architecture direction. The [salvage assessment](SalvageAssessment.md) and [operation inventory](OperationInventory.md) identify reusable principles and operations. The [main backlog](backlog.json) is the source of truth for the architecture path. The [à la carte backlog](a-la-carte-backlog.json) is the separate source of truth for selectable standalone features. Each JSON file owns its feature scope, order, dependencies, and acceptance criteria.

The [main feature briefs](features/main/), [à la carte briefs](features/a-la-carte/), and [HTML report](Report.html) are generated views. After changing either JSON backlog, run:

```bash
python3 ArchitectureRework/render_backlog.py
```

The [selected capability catalog](CapabilityCandidates.md) is generated from the à la carte JSON. [DeferredCandidates.md](DeferredCandidates.md) records candidates excluded for now. [TransferInstructions.md](TransferInstructions.md) explains how to bring selected principles and operations into the new architecture.

Priority rank is relative within each backlog, subject to dependencies. The `Now`, `Next`, and `Later` horizons express relative priority, not a schedule. Every item names its deliverable artifacts, file formats, and implementation language decision. `open` means select the language during that item; `chosen` records the decision; `inherit_host` means use AR-01's choice unless a measured constraint requires a separate process; `not_applicable` means the item only produces documents or data. AR-01 starts a local microserver with backlog operations and records the runtime language decision. AR-07 ends the main backlog by integrating the architecture into that server.

[Tracking.md](Tracking.md) describes the progress and decision mechanism. The planning backlogs stay separate from [progress.json](progress.json); use `track_progress.py` to record status changes and attributed decisions, then review the generated briefs and report.
