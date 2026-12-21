# AR-06 — Per-run agent blackboard

> Generated from [backlog.json](../../backlog.json). Edit the JSON source of truth, then run `python3 ArchitectureRework/render_backlog.py`.

- **Priority within main:** 5
- **Horizon:** Next
- **Kind:** capability
- **Depends on:** AR-05

## Problem

Collaborating agents need durable, attributable findings and blockers across their separate tasks.

## Build

- Select create, post, filtered read, and close operations from the existing blackboard behavior.
- Expose scoped MCP tools and resources for a run, with the server owning persistence and access boundaries.

## Acceptance criteria

- An overseer and three executors can exchange findings through one run's board.
- A second run has an isolated board, and completed entries remain inspectable.

## Deliverables

- **Blackboard operation contract** — JSON Schema (.schema.json). Define scoped create, post, read, and close operations.
- **Per-run event log** — JSON Lines (.jsonl). Persist attributable findings and status.
- **Blackboard service and MCP adapter** — host-language source files; extension follows AR-01. Expose the selected operations to agents.

## Implementation language

**Decision:** inherit host from AR-01. Use the AR-01 host language; re-evaluate persistence if concurrency evidence requires it.

## Source references

- [ArchitectureRework/Strategy.md](../../../ArchitectureRework/Strategy.md)
- [Tools/blackboard/blackboard.py:82](../../../Tools/blackboard/blackboard.py)
- [Backlog/0042_cross-session-blackboard-for-parallel-work-chunks.md](../../../Backlog/0042_cross-session-blackboard-for-parallel-work-chunks.md)

## Progress

**Current status:** not_started. [Full history](../../progress.json).

No feature decisions recorded yet.
