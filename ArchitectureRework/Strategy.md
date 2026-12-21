# Architecture rework: initial strategy

**Status:** Agreed direction for the rework investigation, 2026-12-20. This is an architecture strategy, not a completed design or a decision to migrate every existing tool.

**Original audit point 1:** Complete. The maintenance concern is valid; pursue an incremental plugin and MCP pilot using this strategy. Point 2 is captured in the salvage assessment. The [main backlog](backlog.json) builds a local microserver; the [à la carte backlog](a-la-carte-backlog.json) holds standalone capabilities for later selection.

## Purpose

Reduce the cost of maintaining agent instructions, host integrations, tools, and local servers while retaining the outcomes we deliberately choose. Start with one bounded capability and use its results to guide wider adoption. This document is the baseline for the salvage assessment and feature backlog that follow.

## Architecture decisions

### 1. Apply the pattern per capability

A standalone capability, such as Feature Review, may own its domain operations, adapters, and storage. The local microserver begins with a backlog capability so the rework has a place to iterate; related backlog functions extend it. A common host can load multiple capability plugins; each plugin supplies only the operations and adapters it needs. Shared infrastructure and libraries are reused where capabilities genuinely need the same behavior. This avoids rebuilding the architecture for every feature and a single central service that owns every tool.

A plugin declares its identity and version, operations and input/output contracts, dependencies, permission needs, storage migrations if any, and optional CLI, web, or MCP exposure. The first pilot should establish the smallest useful contract rather than making every field mandatory from the start. Independent servers may host different capability groups, while related functions can extend an existing server.

### 2. Keep entry adapters beside one another

Browser HTTP, CLI, and MCP are peer entry points into the same application operations. MCP exposes agent-facing tools, resources, and prompts; it does not own domain rules or replace the browser UI. A selected capability exposes only the entry points it needs; existing CLI and browser interfaces need not be reproduced. An MCP server is useful where a structured agent-facing interface reduces host-specific instructions or custom integration code; it is not a requirement for every command.

Application services own validation, revisions, task routing, workflow coordination, and domain decisions. Outbound adapters handle persistence, external tools, background jobs, and agent-host launch details. JSON, SQLite, and YAML are persistence choices, not the domain model.

![Capability architecture with agent templates](diagrams/capability-architecture.svg)

### 3. Compile minimal context, then resolve more on demand

The host starts an agent with a small bootstrap: essential safety and permission instructions, project identity, and how to contact the context service. The agent submits its goal and known constraints. The context service checks that request against the project's route definitions and state, then returns a compact initial packet: selected instructions or references, their versions, the route, and the reason for selection. The agent requests additional context as new systems or decisions arise. The service records what it supplied.

The agent's description is input to routing, not the sole routing decision. Mandatory material is supplied even when the agent did not know to request it. A role template may narrow available capabilities but cannot expand host permissions. Higher-priority host safety and permission settings remain host-owned and cannot be replaced by a context response.

There must be one authoritative routing definition. The proposed destination is a versioned, structured route manifest used by both the compiler and an on-demand resolver. Rules, processes, and skills remain Markdown source material. A readable router can be generated from that manifest for humans and direct agent sessions; it must not become a second independently maintained route table. During transition, run compiler selections in shadow mode and compare them with actual agent loads before promoting the manifest.

![Current and proposed context routing](diagrams/context-routing-comparison.svg)

### 4. Separate agent workflow decisions from agent launch

The task router chooses a workflow or direct-task route. The workflow coordinator creates the run, selects its next task and agent role, applies concurrency, retry, dependency, and approval rules, and records progress. The context assembler resolves the selected role template, task goal, project sources, and run state into a bounded agent task. The coordinator checks that prepared task before dispatch.

The Agent Runner Adapter translates the prepared task into supported Codex, Claude, or other host options, then launches, monitors, and stops the agent. It reports unsupported options instead of silently pretending to apply them. The host applies its baseline configuration. The runner returns a handle and completion result to the coordinator, which owns run state.

Define two separate, versioned template concepts:

- **Agent role template:** purpose, instructions, context selectors, allowed capabilities, model preference, output contract, and limits.
- **Workflow template:** roles and actions, routing conditions, parallel splits and joins, approvals, retry limits, and completion conditions.

![Single-agent spawn flow](diagrams/agent-spawn-flow.svg)

### 5. Give collaborating agents a durable blackboard

A workflow may start an overseer agent to split uncertain work and synthesize results, then dispatch independent executor agents. Agents exchange findings, blockers, status, and artifact references through a per-run blackboard exposed through MCP tools and resources. The server owns the underlying durable store, agent dispatch, limits, and completion checks. Server-side operations can use the blackboard's application API directly; they do not need to call their own MCP endpoint.

An overseer is justified when task division or synthesis requires judgment. A fixed set of independent tasks can be dispatched and joined by the coordinator without another agent. For parallel code writers, the workflow must also define isolation and integration rules; the sample below is a read-only audit.

![Overseer and executor sample](diagrams/overseer-flow.svg)

## Implementation approach

1. Start a local microserver with project-scoped backlog list, detail, create, edit, and priority operations. Establish the small plugin contract and register one operation. This is the first vertical slice, not a late dashboard addition.
2. Transfer scoped instruction packs and define a structured route manifest. Run the context compiler in shadow mode and compare selections with actual agent loads, including task changes discovered mid-run.
3. Add a minimal role template and deterministic workflow coordinator with a simulated runner. Test dispatch, result collection, approval pauses, and failure handling before selecting a graph runtime or visual editor.
4. Select blackboard operations for a multi-agent sample and expose them through a scoped MCP interface. Compare the sample with direct coordination to establish when an overseer adds value.
5. Integrate the plugin host, compiler, coordinator, runner, blackboard, and backlog into the local microserver. Measure contract clarity, cross-host behavior, and maintenance cost. Choose the implementation language on reviewability and operational fit; C# is a candidate, not a repo-wide mandate.
6. Select standalone capabilities from the à la carte backlog as concrete use cases arise. Migrate existing data, workflows, or callers individually when needed.

## Evaluation criteria

- A direct agent session and a compiler-assisted session can reach the same applicable rules and processes.
- The initial context is small, and additional sources can be resolved during work without losing source provenance.
- One route definition drives compiler decisions and the human-readable fallback.
- Each entry adapter selected for the pilot reaches the intended domain outcome.
- Run state, approvals, agent limits, and completion remain inspectable after a session ends.
- Host-specific launch options and unsupported capabilities are explicit.
- The local microserver reduces duplicated wiring or maintenance effort enough to justify its new components, and its backlog works from the first vertical slice.

## Open design choices

- Which bounded capability and operation should be the first pilot?
- What is the route manifest schema, and which current routing statements can be made deterministic without losing useful judgment?
- Which host launch capabilities are actually available and verifiable for Codex and Claude in the target environment?
- Which storage and language choices best fit the pilot and the engineer's ability to review it?
- What exact blackboard MCP operations, permissions, and update semantics are needed for the first multi-agent run?
- Does the demonstrated workflow need a graph runtime, or is a small deterministic runner sufficient?

## Current evidence and boundaries

- The present bootstrap loads four core files, then asks the agent to follow the router: [`AGENTS.md:3`](../AGENTS.md) and [`Rules/MetaRouter.md:3`](../Rules/MetaRouter.md). The router's current task-to-file mappings are in [`Rules/MetaRouter.md:132`](../Rules/MetaRouter.md).
- Codex's installer path links skills but does not install the Claude hooks or support the same transcript tracking: [`Tools/setup/README.md:68`](../Tools/setup/README.md). Host capabilities must be checked for each selected operation.
- Feature state already has revision-checked, atomic JSON updates: [`Tools/feature-state/README.md:3`](../Tools/feature-state/README.md). This is a candidate integrity pattern if new mutable state needs it.
- The existing blackboard is an append-only JSONL log with a CLI and importable functions, not yet an MCP interface: [`Tools/blackboard/README.md:1`](../Tools/blackboard/README.md), [`Tools/blackboard/README.md:25`](../Tools/blackboard/README.md).
- Open backlog item 0050 already covers reusable agent execution architectures and calls for a small-runner-versus-graph comparison: [`Backlog/0050:9`](../Backlog/0050_implement-a-way-to-design-agent-execution-architec.md), [`Backlog/0050:44`](../Backlog/0050_implement-a-way-to-design-agent-execution-architec.md). Rework backlog planning should reconcile with it.
