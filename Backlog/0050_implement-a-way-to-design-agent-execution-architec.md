# 0050 — Design reusable agent execution architectures

- **Priority:** Medium
- **Effort:** Large
- **Lane:** feature
- **Depends on:** none
- **Status:** Open

## Problem

Engineers can describe multi-agent workflows in prompts and process Markdown,
but cannot save, edit, and test them as reusable execution graphs. A visual editor
along the lines of Unity's Animator Controller would let an engineer compose
actions and decision gates, see how work splits and rejoins, and revise the
workflow before using it on another feature.

The first template should take an approved feature plan, identify independent
work chunks, and assign them to a bounded set of coordinator agents. Each
coordinator can delegate to lower-cost workers where the selected harness
supports that model choice. Coordinators share findings, blockers, and artifact
references through a blackboard. Independent adversarial reviewers challenge
the proposal and implementation, and separate rules reviewers check conformance
with the approved design and project rules. Findings should lead to targeted
rework or an engineer decision.

The repo has several building blocks. [The Mermaid editor](../Tools/mermaid-graph/README.md)
offers visual node and edge editing for class diagrams.
[The dashboard's routing graph](../Tools/dashboard/graph_view.py) displays
existing rules and routes (see 0024).
[The blackboard CLI](../Tools/blackboard/README.md) provides a shared append-only
log across sessions (0042), and [the dashboard launcher](../Tools/dashboard/agent_launch.py)
starts individual agent sessions. [CreateFeature](../Processes/CreateFeature/index-v3.md)
defines engineer approval gates, and [the audit skill](../Skills/audit/SKILL.md)
already specifies independent C# rules review. What is missing is a workflow
definition that connects actions, handoffs, and gates to a repeatable run.

The graph approach is viable in principle. LangGraph documents shared state,
orchestrator–worker delegation, and evaluator feedback loops. Langflow shows that
connected workflow components can be authored and tested visually. This repo
still needs to prove that a workflow can drive its own session, review, and approval
mechanisms. [LangGraph workflow patterns](https://docs.langchain.com/oss/python/langgraph/workflows-agents),
[Langflow visual editor](https://docs.langflow.org/workspace-overview/).

## Build

- Compare a small local runner with adapting an existing graph runtime such as
  LangGraph. Use the same sample workflow to evaluate parallel joins, bounded
  rework, persisted state, approval pauses, and integration with the repo's
  agent harnesses. Record the choice before committing to an editor or runtime.
- Define a versioned, Git-trackable template format with typed action and gate
  nodes, conditional transitions, input and output references, parallel splits
  and joins, and explicit retry and concurrency limits. Keep per-run state and
  blackboard entries in project reports so templates can be reused with new inputs.
- Build a local visual editor. Evaluate reuse of the Mermaid editor's canvas
  and node/edge editing controls, with workflow validation and persistence
  driven by the template format. Support opening a template, editing actions
  and transitions, and previewing the execution plan before a run.
- Implement a deterministic runner with a simulated agent adapter first. Then
  connect one supported live harness through the repo's launch and model
  configuration. Resolve roles against supported model presets and show the
  selected model or configured fallback. Use isolated worktrees for parallel
  writers and one existing blackboard per run for coordinator handoffs. Persist
  node outcomes, review findings, and artifact references for inspection.
- Ship the feature-decomposition template as the first example. Route the plan
  through an adversarial design review, run independent chunks in parallel
  after approval, then join their results for adversarial implementation review
  and project rules review. Route failed checks to bounded rework or engineer
  review. Preserve CreateFeature's approval gates and the existing governance
  decisions when invoking tools. Document how to validate and simulate a revised
  template and opt into a live run.

## Acceptance criteria

- An engineer can open the example in the visual editor, change a node and
  transition, save it, and reopen a graph with equivalent execution settings.
- Validation identifies the affected node or transition for dangling edges,
  unreachable nodes, invalid joins, or unbounded rework before launching agents.
- A simulated run splits two independent chunks, runs them within the configured
  limit, and waits for both at the join. Each coordinator can read the other
  chunk's blackboard entries, and a second run starts with its own board.
- Simulated review failures route back to the affected work within the retry
  limit and pause for an engineer when that limit is reached. Both review roles
  record attributable findings, and a pending approval or blocked governance
  decision prevents the dependent action from running.
- A live smoke test on a disposable feature shows separate writer worktrees,
  the resolved model or explicit fallback for each dispatched role, and an
  inspectable trace linking the workflow version, node outcomes, review evidence,
  and resulting artifacts.
