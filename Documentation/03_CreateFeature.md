# Create Feature Process

New features use the four-phase [version 3 workflow](../Processes/CreateFeature/index-v3.md). Start with `/feature <FeatureName> [path to GDD] [--ignoreOptional true]`. The default for `--ignoreOptional` is false. Every phase ends at a gate requiring explicit engineer approval. The agent records a gate in `state.json` before continuing; `<FeatureName>_Progress.md` is its generated view.

| Phase | Work | Gate evidence |
| --- | --- | --- |
| 1 Intake and Discovery | Review the GDD, inspect affected systems, and review representative inputs in parallel using Haiku for Claude Code or Luna for Codex when available. Reconcile discovery and design after all three reviews finish and register the discovery report. | Confirmed GDD, scope, and reconciled findings approved. Record any accepted input gaps with owners and affected design decisions. |
| 2 Design and Planning | Use discovery evidence to choose contracts and diagrams and prepare the TDD, task list, categorized use cases, and section decisions. Register the design report and planning artifacts. | Design and implementation plan approved before code. |
| 3 Implementation | Preview and apply V0 scaffolds when the approved design includes a scaffold-compatible class diagram. Create category test classes, implement tasks, and complete behavior, boundary, and integration checks. | Implementation report, test results, and checklist approved. |
| 4 Verification and Learning | Audit the feature, compare plan with actual work, run five evidence reviews, and link measured LLM Performance data. | Final report and learning decisions approved. |

Each use-case permutation needs stable ID, inputs or preconditions, action, expected outcome, and unit or integration classification. The TDD mirrors the canonical categories in collapsible blocks. Implementation tasks carry a **Related Use Case** reference. One test can count for both behavior and boundary coverage when its assertions prove both. Integration permutations appear under collapsible Future Work with their target environment and reason for deferral.

Existing features resume with their recorded workflow and approvals. Version 2 uses [its four-phase index](../Processes/CreateFeature/index.md). Version 1 uses [the eight-phase index](../Processes/CreateFeature/legacy-index.md). An engineer can explicitly run `/migrate-feature-workflow <FeatureName>` for an active v2 feature. Intake and design move to v3 discovery with past approvals preserved as history. Implementation and verification keep their phase and approvals. Migration previews the mapping, checks the input fingerprint on apply, and backs up state and Progress.

The working folder comes from `Tools/setup/project_config.py --project <project-root> get features`. It contains `<FeatureName>_TDD.md`, `_TaskList.md`, `_UseCases.md`, `state.json`, generated `_Progress.md`, reports and diagram sources. Resume with `/resume-work <FeatureName>`; it selects the phase index by `workflow_version`.

## Working Across Sessions

| Task | Workflow |
| --- | --- |
| Close a feature | `/close-feature <Name> [reason]` — status picker (abandoned, superseded, on_hold, complete); reason appended to `## Closed history` section in Progress. |
| Reopen a closed feature | `/reopen-feature [Name]` — return a closed (not complete) feature to in_progress. No name → choose from closed features. |
| List closed features | `session_lifecycle.py features --closed` — lists all closed features that can be reopened (complete features omitted). |
| List active features | `/active-features` — shows current phase, status, next step for each in-progress feature. Closed features are hidden. |

### Phase 3 Implementation report

Record the Mermaid scaffold preview outcome in the Implementation report. Include how the preview-generated paths compared with the approved File Plan, who owns the scaffold work, and any unsupported Mermaid constructs. Explicitly record `None` if the preview found no unsupported constructs. If a migrated feature lacks historical preview evidence, record the outcome as `Unavailable`. Use `Skipped` only when there is evidence that the preview was skipped.

### Phase 3 task proposals

Register each task proposal under its `task_Tn_plan` artifact role. The feature preview shows its use-case IDs, task-wide file table, and numbered batch tables. Follow the [task plan format](17_Publishing.md#phase-3-task-plan-artifact).
