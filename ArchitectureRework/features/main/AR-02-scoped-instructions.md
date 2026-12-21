# AR-02 — Minimal bootstrap and scoped instruction packs

> Generated from [backlog.json](../../backlog.json). Edit the JSON source of truth, then run `python3 ArchitectureRework/render_backlog.py`.

- **Priority within main:** 2
- **Horizon:** Now
- **Kind:** foundation
- **Depends on:** None

## Problem

Always-loaded rules mix portable principles with language, host, and project guidance, increasing context size and coupling.

## Build

- Define the minimal agent bootstrap and pack metadata for core, language, workflow, capability, and project scopes.
- Transfer the selected architectural, coding, resource, and evidence principles using TransferInstructions.md; keep source attribution.

## Acceptance criteria

- An agent starts with only the bootstrap and can identify how to request further context.
- Core principles are available without loading C#, Unity, Claude, or project-specific detail unless selected.

## Deliverables

- **Minimal agent bootstrap** — Markdown (.md). Give project identity, safety baseline, and context-service instructions.
- **Scoped instruction packs** — Markdown (.md). Carry selected core, C#, workflow, and project guidance.
- **Pack metadata** — JSON (.json). Record scope, version, and source attribution.

## Implementation language

**Decision:** not applicable. This item is documentation and data; no runtime implementation language is required.

## Source references

- [ArchitectureRework/SalvageAssessment.md](../../../ArchitectureRework/SalvageAssessment.md)
- [Rules/ArchitecturalPrinciples.md:10](../../../Rules/ArchitecturalPrinciples.md)
- [Rules/CodingStandards.md:10](../../../Rules/CodingStandards.md)
- [Rules/ResourceManagementRules.md:9](../../../Rules/ResourceManagementRules.md)

## Progress

**Current status:** not_started. [Full history](../../progress.json).

No feature decisions recorded yet.
