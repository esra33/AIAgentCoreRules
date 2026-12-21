# AR-03 — Route manifest and context compiler

> Generated from [backlog.json](../../backlog.json). Edit the JSON source of truth, then run `python3 ArchitectureRework/render_backlog.py`.

- **Priority within main:** 3
- **Horizon:** Now
- **Kind:** foundation
- **Depends on:** AR-02

## Problem

Routing is embedded in Markdown, and agents must manually determine which additional instructions and sources apply as work changes.

## Build

- Define one versioned route manifest and compile a compact initial context packet with provenance and reasons for selection.
- Provide on-demand context resolution and compare selections with current agent loads in shadow mode.

## Acceptance criteria

- A task receives the applicable mandatory material without relying solely on its self-description.
- A later request returns additional scoped context with source versions and no second independently edited route table.

## Deliverables

- **Route manifest** — JSON (.json). Hold the single routing definition.
- **Context packet contract** — JSON Schema (.schema.json). Define selected sources, versions, and reasons.
- **Context compiler and resolver** — host-language source files; extension follows AR-01. Compile initial and on-demand context.
- **Shadow comparison report** — JSON and Markdown (.json/.md). Compare compiler choices with actual loads.

## Implementation language

**Decision:** inherit host from AR-01. Use the AR-01 host language unless a measured constraint justifies a separate process.

## Source references

- [ArchitectureRework/Strategy.md](../../../ArchitectureRework/Strategy.md)
- [Rules/MetaRouter.md:132](../../../Rules/MetaRouter.md)
- [Backlog/0036_context-composer-step.md](../../../Backlog/0036_context-composer-step.md)

## Progress

**Current status:** not_started. [Full history](../../progress.json).

No feature decisions recorded yet.
