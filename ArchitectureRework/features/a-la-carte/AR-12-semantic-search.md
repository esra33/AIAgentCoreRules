# AR-12 — Semantic code search

> Generated from [a-la-carte-backlog.json](../../a-la-carte-backlog.json). Edit the JSON source of truth, then run `python3 ArchitectureRework/render_backlog.py`.

- **Priority within a-la-carte:** 6
- **Horizon:** Later
- **Kind:** capability
- **Depends on:** AR-03

## Problem

Exact routing and graph queries may miss concept-level searches in code and documentation.

## Build

- Add an optional index and query provider with replaceable backend configuration.
- Return ranked results with source references and make unavailability explicit.

## Acceptance criteria

- A concept query returns source-linked results when the provider is available.
- Context compilation still works when the provider is absent.

## Deliverables

- **Search result contract** — JSON Schema (.schema.json). Return ranked results with source references.
- **Search index** — provider-specific index files; decide in this item. Store embeddings or other retrieval data.
- **Index and query provider** — runtime source files; extension follows language decision. Provide optional concept retrieval.

## Implementation language

**Decision:** open. Choose provider and language together; document the index format before implementation.

## Source references

- [Tools/semantic-search/index_build.py:30](../../../Tools/semantic-search/index_build.py)
- [Tools/semantic-search/_lookup_engine.py:72](../../../Tools/semantic-search/_lookup_engine.py)
- [ArchitectureRework/OperationInventory.md](../../../ArchitectureRework/OperationInventory.md)

## Progress

**Current status:** not_started. [Full history](../../progress.json).

No feature decisions recorded yet.
