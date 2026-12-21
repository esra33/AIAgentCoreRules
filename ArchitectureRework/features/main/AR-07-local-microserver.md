# AR-07 — Local microserver with built-in backlog

> Generated from [backlog.json](../../backlog.json). Edit the JSON source of truth, then run `python3 ArchitectureRework/render_backlog.py`.

- **Priority within main:** 6
- **Horizon:** Next
- **Kind:** integration
- **Depends on:** AR-01, AR-03, AR-05, AR-06

## Problem

The local microserver begins with backlog operations in AR-01; the remaining architecture pieces need to work together in that server so future capabilities can be added and exercised.

## Build

- Integrate the plugin host, context compiler, workflow coordinator, runner adapter, and per-run blackboard behind application services and selected MCP/web entry points.
- Keep the existing backlog service as the server’s planning surface while adding task launch, context requests, run inspection, and blackboard views needed for the sample interaction.
- Keep execution status tracking separate until its design is chosen after the backlog is ready.

## Acceptance criteria

- The local microserver continues to show and edit the main and à la carte backlogs, including priority and dependencies.
- A sample task requests context, runs through the coordinator, and records a result and blackboard entry visible through the server.
- A new capability can be registered and tried without rebuilding the server architecture.
- Backlog operations were present from AR-01 and remain usable after integration.

## Deliverables

- **Integrated local microserver** — host-language source files; extension follows AR-01. Combine plugin, context, workflow, runner, and blackboard services.
- **Local workbench view** — HTML/CSS/JavaScript (.html/.css/.js). Show backlogs, context requests, runs, and blackboard results.
- **Selected web and MCP contracts** — JSON Schema (.schema.json). Describe the operations exposed by the integrated server.

## Implementation language

**Decision:** inherit host from AR-01. Keep the AR-01 host language for the integrated server.

## Source references

- [ArchitectureRework/Strategy.md](../../../ArchitectureRework/Strategy.md)
- [ArchitectureRework/backlog.json](../../../ArchitectureRework/backlog.json)
- [Backlog/0039_add-a-standardized-backlog-mechanism.md](../../../Backlog/0039_add-a-standardized-backlog-mechanism.md)
- [Tools/dashboard/dashboard_server.py:221](../../../Tools/dashboard/dashboard_server.py)

## Progress

**Current status:** not_started. [Full history](../../progress.json).

No feature decisions recorded yet.
