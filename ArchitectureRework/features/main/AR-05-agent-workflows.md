# AR-05 — Agent templates, workflow coordinator, and runner

> Generated from [backlog.json](../../backlog.json). Edit the JSON source of truth, then run `python3 ArchitectureRework/render_backlog.py`.

- **Priority within main:** 4
- **Horizon:** Next
- **Kind:** foundation
- **Depends on:** AR-01, AR-03

## Problem

Agent roles, handoffs, gates, and launches are described in prompts or host-specific commands rather than reusable, inspectable runs.

## Build

- Define versioned role and workflow templates, a task router, context assembler, and deterministic coordinator with bounded concurrency and retries.
- Start with a simulated runner, then implement one host adapter that reports unsupported options explicitly.

## Acceptance criteria

- A simulated run dispatches tasks, pauses at an approval gate, handles a failure, and records outcomes.
- A live adapter launches and monitors a prepared task without taking ownership of routing or run state.

## Deliverables

- **Role and workflow templates** — JSON (.json). Define roles, actions, gates, splits, joins, and limits.
- **Coordinator and runner adapter** — host-language source files; extension follows AR-01. Dispatch and monitor prepared tasks.
- **Run trace contract** — JSON Schema (.schema.json). Make decisions and outcomes inspectable.

## Implementation language

**Decision:** inherit host from AR-01. Use the AR-01 host language unless the agent host requires a separate adapter process.

## Source references

- [ArchitectureRework/Strategy.md](../../../ArchitectureRework/Strategy.md)
- [Backlog/0050_implement-a-way-to-design-agent-execution-architec.md](../../../Backlog/0050_implement-a-way-to-design-agent-execution-architec.md)
- [Tools/session-lifecycle/resume_launch.py:138](../../../Tools/session-lifecycle/resume_launch.py)

## Progress

**Current status:** not_started. [Full history](../../progress.json).

No feature decisions recorded yet.
