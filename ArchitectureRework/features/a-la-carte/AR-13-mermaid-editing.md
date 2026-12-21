# AR-13 — Mermaid diagram editing

> Generated from [a-la-carte-backlog.json](../../a-la-carte-backlog.json). Edit the JSON source of truth, then run `python3 ArchitectureRework/render_backlog.py`.

- **Priority within a-la-carte:** 7
- **Horizon:** Later
- **Kind:** capability
- **Depends on:** AR-01

## Problem

Diagram workflows may need structured edits and conflict-aware saves rather than raw text replacement.

## Build

- Select diagram parse, edit, and save operations behind a capability boundary.
- Add a browser editor only if the chosen workflow needs human visual editing.

## Acceptance criteria

- A structured change updates a diagram and preserves an inspectable source file.
- A stale save is rejected with a conflict that can be resolved by rereading.

## Deliverables

- **Diagram source** — Mermaid (.mmd). Keep editable diagrams as text.
- **Diagram operation contract** — JSON Schema (.schema.json). Define parse, edit, save, and conflict responses.
- **Diagram service** — runtime source files; extension follows language decision. Apply structured edits.
- **Optional visual editor** — HTML/CSS/JavaScript (.html/.css/.js). Support human editing if selected.

## Implementation language

**Decision:** open. Choose per capability; a browser editor does not determine the service language.

## Source references

- [Tools/mermaid-graph/diagram.py:29](../../../Tools/mermaid-graph/diagram.py)
- [Tools/mermaid-graph/server.py:151](../../../Tools/mermaid-graph/server.py)
- [ArchitectureRework/OperationInventory.md](../../../ArchitectureRework/OperationInventory.md)

## Progress

**Current status:** not_started. [Full history](../../progress.json).

No feature decisions recorded yet.
