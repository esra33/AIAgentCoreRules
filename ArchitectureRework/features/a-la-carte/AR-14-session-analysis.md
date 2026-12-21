# AR-14 — Session and retrospective analysis

> Generated from [a-la-carte-backlog.json](../../a-la-carte-backlog.json). Edit the JSON source of truth, then run `python3 ArchitectureRework/render_backlog.py`.

- **Priority within a-la-carte:** 8
- **Horizon:** Later
- **Kind:** capability
- **Depends on:** AR-05

## Problem

The new run architecture needs useful observation, while current session analysis depends on host-specific transcript formats.

## Build

- Select run history, usage, and retrospective measures supported by the chosen runner adapters.
- Report unsupported host measures rather than inventing equivalent telemetry.

## Acceptance criteria

- A completed run has an inspectable summary linked to its template and outputs.
- Unavailable metrics are labeled unavailable and do not block the run.

## Deliverables

- **Run summary contract** — JSON Schema (.schema.json). Define supported metrics and missing-data markers.
- **Retrospective report** — Markdown (.md) or HTML (.html); select when used. Present selected run findings.
- **Analysis service** — runtime source files; extension follows language decision. Read supported host and run data.

## Implementation language

**Decision:** open. Choose after runner telemetry and host formats are known.

## Source references

- [Tools/session-analysis/session_meta_report.py:933](../../../Tools/session-analysis/session_meta_report.py)
- [Tools/session-support/session_monitor.py:2234](../../../Tools/session-support/session_monitor.py)
- [ArchitectureRework/OperationInventory.md](../../../ArchitectureRework/OperationInventory.md)

## Progress

**Current status:** not_started. [Full history](../../progress.json).

No feature decisions recorded yet.
