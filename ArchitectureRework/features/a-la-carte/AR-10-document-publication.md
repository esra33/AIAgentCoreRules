# AR-10 — Document publication

> Generated from [a-la-carte-backlog.json](../../a-la-carte-backlog.json). Edit the JSON source of truth, then run `python3 ArchitectureRework/render_backlog.py`.

- **Priority within a-la-carte:** 4
- **Horizon:** Later
- **Kind:** capability
- **Depends on:** AR-01

## Problem

Publishing is an external effect with a distinct request, decision, and recovery boundary.

## Build

- Define explicit publish requests, validation, and a resumable result journal for selected destinations.
- Require the selected workflow's approval before publishing and expose status for inspection.

## Acceptance criteria

- A publish request is checked before any external write.
- A failed or interrupted publication can be inspected and resumed without assuming completion.

## Deliverables

- **Publish request and journal contracts** — JSON Schema (.schema.json). Define validated requests and resumable outcomes.
- **Publication journal** — JSON Lines (.jsonl) or SQLite (.db); decide in this item. Record external steps for inspection and recovery.
- **Publisher service** — runtime source files; extension follows language decision. Perform selected destination writes after approval.

## Implementation language

**Decision:** open. Choose per destination and recovery requirements; storage format is settled during this feature.

## Source references

- [Tools/publish/publish.py:44](../../../Tools/publish/publish.py)
- [Tools/publish/publish.py:153](../../../Tools/publish/publish.py)
- [ArchitectureRework/SalvageAssessment.md](../../../ArchitectureRework/SalvageAssessment.md)

## Progress

**Current status:** not_started. [Full history](../../progress.json).

No feature decisions recorded yet.
