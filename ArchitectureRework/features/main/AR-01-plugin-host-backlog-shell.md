# AR-01 — Plugin host and backlog microserver shell

> Generated from [backlog.json](../../backlog.json). Edit the JSON source of truth, then run `python3 ArchitectureRework/render_backlog.py`.

- **Priority within main:** 1
- **Horizon:** Now
- **Kind:** foundation
- **Depends on:** None

## Problem

The rework needs a local place to iterate from the beginning, plus a shared boundary for registering capabilities and exposing selected operations.

## Build

- Define a small versioned capability descriptor for identity, operations, dependencies, permissions, and optional adapters.
- Start the local microserver with project-scoped backlog list, detail, create, edit, and reprioritize operations plus a basic HTML view; read the main and à la carte JSON backlogs distinctly.
- Register one simple operation through the plugin host and report invalid or unsupported registrations clearly.

## Acceptance criteria

- The local microserver starts and shows both backlogs with their priorities and dependencies.
- An engineer can add, edit, and reorder an item through the microserver without editing generated Markdown or HTML.
- A standalone capability registers and exposes one operation without modifying the host dispatch code.
- The host rejects duplicate identifiers, missing dependencies, and invalid contracts with actionable errors.
- The runtime language is chosen and recorded before dependent host-language work begins.

## Deliverables

- **Capability and backlog contracts** — JSON Schema (.schema.json). Define plugin registration and backlog data.
- **Local backlog view** — HTML/CSS/JavaScript (.html/.css/.js). List, inspect, create, edit, and reorder both backlogs.
- **Microserver and plugin host** — runtime source files; extension follows language decision. Serve the first vertical slice.
- **Runtime language decision** — Markdown (.md). Record the chosen language and the HTTP/MCP integration evidence.

## Implementation language

**Decision:** open (C#, Java, C++). Choose C#, Java, or C++ after a small local HTTP and MCP integration spike; favor code reviewability and iteration cost.

## Source references

- [ArchitectureRework/Strategy.md](../../../ArchitectureRework/Strategy.md)
- [ArchitectureRework/backlog.json](../../../ArchitectureRework/backlog.json)
- [ArchitectureRework/a-la-carte-backlog.json](../../../ArchitectureRework/a-la-carte-backlog.json)
- [Backlog/0039_add-a-standardized-backlog-mechanism.md](../../../Backlog/0039_add-a-standardized-backlog-mechanism.md)
- [Tools/setup/validate_capabilities.py:74](../../../Tools/setup/validate_capabilities.py)

## Progress

**Current status:** not_started. [Full history](../../progress.json).

**Current decisions:**

- T-0003: When must the backlog mechanic exist? → In the first local microserver slice
- T-0005: How will the runtime language be chosen? → Record deliverables now; select AR-01 runtime language after a small HTTP and MCP integration spike
