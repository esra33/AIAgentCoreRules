# AR-11 — Code context graph

> Generated from [a-la-carte-backlog.json](../../a-la-carte-backlog.json). Edit the JSON source of truth, then run `python3 ArchitectureRework/render_backlog.py`.

- **Priority within a-la-carte:** 5
- **Horizon:** Later
- **Kind:** capability
- **Depends on:** AR-01

## Problem

Coding agents may need targeted code structure without opening large files.

## Build

- Select read-only search, type detail, and relationship queries from the current graph behavior.
- Provide a separately invoked refresh operation if the chosen workflow needs current index data.

## Acceptance criteria

- A query returns targeted, attributable code structure with a clear stale-index signal.
- The context compiler can request a selected query without embedding graph storage details.

## Deliverables

- **Code graph index** — SQLite (.db). Store searchable structure.
- **Query contract** — JSON Schema (.schema.json). Define search, type detail, and relationships.
- **Indexer and query service** — runtime source files; extension follows language decision. Build and read the graph.

## Implementation language

**Decision:** open. Choose per indexing ecosystem and selected project languages.

## Source references

- [Tools/code-graph/graph_db.py:87](../../../Tools/code-graph/graph_db.py)
- [Tools/code-graph/graph_server.py:44](../../../Tools/code-graph/graph_server.py)
- [ArchitectureRework/OperationInventory.md](../../../ArchitectureRework/OperationInventory.md)

## Progress

**Current status:** not_started. [Full history](../../progress.json).

No feature decisions recorded yet.
