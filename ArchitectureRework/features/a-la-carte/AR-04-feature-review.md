# AR-04 — Standalone Feature Review

> Generated from [a-la-carte-backlog.json](../../a-la-carte-backlog.json). Edit the JSON source of truth, then run `python3 ArchitectureRework/render_backlog.py`.

- **Priority within a-la-carte:** 1
- **Horizon:** Now
- **Kind:** capability
- **Depends on:** AR-01, AR-03

## Problem

Feature Review is a bounded standalone capability that can validate the architecture after the local microserver foundation is working.

## Build

- Select document/source reads and review thread operations from OperationInventory.md.
- Expose selected operations through a thin MCP adapter and add a human review view only where needed; choose the implementation language after reviewing those operations.

## Acceptance criteria

- A reviewer and an agent can reach the selected review operation through their respective adapters.
- Review state and decisions are owned by the capability.

## Deliverables

- **Review operation contracts** — JSON Schema (.schema.json). Define selected read and decision operations.
- **Review state** — JSON (.json). Store threads, replies, and decisions.
- **Review adapter and service** — runtime source files; extension follows language decision. Serve agent and human review operations.
- **Optional review view** — HTML/CSS/JavaScript (.html/.css/.js). Present sources and decisions to an engineer.

## Implementation language

**Decision:** open (C#, Java, C++). Choose per standalone capability; consider C#, Java, or C++ and interoperability with the host.

## Source references

- [ArchitectureRework/Strategy.md](../../../ArchitectureRework/Strategy.md)
- [Tools/doc-review/sidecar_store.py:30](../../../Tools/doc-review/sidecar_store.py)
- [Tools/doc-review/review_server.py:1263](../../../Tools/doc-review/review_server.py)

## Progress

**Current status:** not_started. [Full history](../../progress.json).

No feature decisions recorded yet.
