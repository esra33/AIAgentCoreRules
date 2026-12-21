# AR-08 — Feature lifecycle and state

> Generated from [a-la-carte-backlog.json](../../a-la-carte-backlog.json). Edit the JSON source of truth, then run `python3 ArchitectureRework/render_backlog.py`.

- **Priority within a-la-carte:** 2
- **Horizon:** Next
- **Kind:** capability
- **Depends on:** AR-01, AR-05

## Problem

Some workflows need durable task state, reports, and transitions, but current feature-state rules are tied to a particular workflow version.

## Build

- Choose state operations à la carte and define a capability-owned schema, transitions, evidence requirements, and revision checks.
- Allow project or workflow rules to add applicable gates without placing approval authority in the context compiler.

## Acceptance criteria

- A selected workflow can create, read, and transition feature state under its declared rules.
- Conflicting writes are rejected and an approval is recorded only after the owning service validates it.

## Deliverables

- **Feature state contract** — JSON Schema (.schema.json). Define state, revisions, transitions, and evidence references.
- **Feature state service** — runtime source files; extension follows language decision. Own reads, writes, and transition validation.
- **Optional progress view** — Markdown (.md) or HTML (.html); select when used. Show state only if the selected workflow needs it.

## Implementation language

**Decision:** open. Choose per capability; favor the host language when the feature runs in the same process.

## Source references

- [ArchitectureRework/SalvageAssessment.md](../../../ArchitectureRework/SalvageAssessment.md)
- [Tools/feature-state/feature_state.py:169](../../../Tools/feature-state/feature_state.py)
- [Tools/feature-state/feature_state.py:335](../../../Tools/feature-state/feature_state.py)

## Progress

**Current status:** not_started. [Full history](../../progress.json).

No feature decisions recorded yet.
