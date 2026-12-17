## apply: on-demand — loaded by [[CreateFeature/index]]

# Phase 3 — Implementation

Read CodingStandards, ArchitecturalPrinciples, TestingRules, and relevant host rules. Implement approved tasks in dependency order and keep task, batch, PR, and file evidence in feature state. Review each batch and run the required audit and typecheck before publishing.

## Step 1 — V0 scaffold and test skeleton

For version 3, use the registered `use_cases` document built in Phase 1 and approved at Gate 2 as the source for categories, scenario IDs, and test classifications.

After Gate 2, run the existing `Tools/mermaid-graph/mermaid-graph.sh scaffold` preview against the approved class diagram; compare generated paths to the File Plan, record unsupported constructs and ownership, then apply. For version 3, if Gate 2 approved a design without a scaffold-compatible class diagram, record that decision in the Implementation report and skip the scaffold. Do not recreate V0 tasks already completed. Create one unit-test class per use-case category, with one named test per unit-testable permutation. Pending tests may remain pending until their implementation task; record that status. Put integration permutations in a collapsible `Future Work — Integration Tests` section with IDs, environment, and reason for deferral.

## Step 2 — Implement and test tasks

For each task, show the full-file proposal with **Related Use Case** IDs, implement it, and update the canonical use-case coverage matrix. Complete JSON deserialization tests for serialized Config fields and behavior and boundary coverage for every unit-testable permutation. One test may satisfy behavior and boundary when its assertions prove both. Add a separate boundary test only for uncovered boundaries. Run tests and compile checks; record actual results rather than inferring a pass.

Register the proposal as a Markdown artifact with role `task_Tn_plan`. Include the associated use-case IDs, the task-wide file table, and numbered batch tables as described in the publish-batch skill.

**Task state sync:** When adding or reopening a task via `feature_state.py task`, also reflect the change in `<Name>_TaskList.md` (stage placement) and, if the TDD's own Development Plan table duplicates task rows, in that table too — both can drift silently.

## Step 3 — Complete integration checklist

Use `integration-checklist` during this phase. Complete registration, generators, manifests, and other wiring in the relevant tasks. Record evidence for each checklist item; use `not_applicable` only with a reason. Manual Editor checks remain incomplete until observed or supplied by the engineer.

## Step 4 — Report and gate

Write and register `<Feature>_Implementation.md` under `3_implementation`: tasks, files, PRs, the Mermaid scaffold preview outcome, test matrix, compile results, integration checklist, and open items.

Before presenting Gate 3, diff `<Name>_TaskList.md` and the TDD's own Development Plan table's status columns against the `tasks[]` state for every task, not just ones touched this session. This catches status drift that can accumulate silently across sessions.

Present Gate 3 after implementation evidence is complete.

Record the Mermaid scaffold preview outcome in the Implementation report. Include how the preview-generated paths compared with the approved File Plan, who owns the scaffold work, and any unsupported Mermaid constructs. Explicitly record `None` if the preview found no unsupported constructs. If a migrated feature lacks historical preview evidence, record the outcome as `Unavailable`. Use `Skipped` only when there is evidence that the preview was skipped.
