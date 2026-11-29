## apply: on-demand — loaded by [[CreateFeature/index]]

# Phase 2 — Discovery and Design

## Step 1 — Survey systems

Read the TDD, UseCases, TaskList, applicable rules, and source-of-truth documents. Divide independent systems or dependencies among read-only subagents when available; otherwise survey sequentially. Require file and line evidence, contracts, integration points, missing sources, and contradictions from each survey. The main agent owns all document edits.

## Step 2 — Reconcile design

Cross-check findings and resolve conflicting claims. Update the TDD File Plan, contracts, diagrams, categorized use cases, task list, and state tasks. Resolve all design TBDs that block code. Record unsupported Mermaid scaffold constructs for V0. Keep the canonical UseCases document and TDD category blocks synchronized.

## Step 3 — Report and gate

Write `<Feature>_DiscoveryDesign.md` with evidence, decisions, changes, missing sources, and unresolved items. Register it using `phase-report` for `2_discovery_design`. A nonempty missing-source list or unresolved blocking design question prevents the gate. Present one gate to the engineer. No code is written before Gate 2 is recorded.
