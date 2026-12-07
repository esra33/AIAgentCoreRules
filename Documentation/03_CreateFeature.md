# Create Feature Process

New features use a four-phase workflow. Start with `/feature <FeatureName> [path to GDD] [--ignoreOptional true]`. The default for `--ignoreOptional` is false. Every phase ends at a gate requiring explicit engineer approval. The agent records a gate in `state.json` before continuing; `<FeatureName>_Progress.md` is its generated view.

| Phase | Work | Gate evidence |
| --- | --- | --- |
| 1 Intake | Convert the GDD, write the TDD, task list and canonical categorized UseCases document. Record optional-section omissions and reasons. | Scope, sections and use cases approved. |
| 2 Discovery and Design | Survey systems with read-only workers where available, reconcile evidence into the TDD, and write one report. | Design report approved before code. |
| 3 Implementation | Preview and apply V0 Mermaid scaffolds, create category test classes, implement tasks, finish JSON/behavior/boundary tests and integration checks. | Implementation report, test results and checklist approved. |
| 4 Verification and Learning | Audit the feature, compare plan with actual work, run five evidence reviews, and link measured LLM Performance data. | Final report and learning decisions approved. |

Each use-case permutation needs stable ID, inputs or preconditions, action, expected outcome, and unit or integration classification. The TDD mirrors the canonical categories in collapsible blocks. Implementation tasks carry a **Related Use Case** reference. One test can count for both behavior and boundary coverage when its assertions prove both. Integration permutations appear under collapsible Future Work with their target environment and reason for deferral.

Existing version-1 features continue on the original eight phases in `Processes/CreateFeature/legacy-index.md`; their state, gates, reports, sessions, PRs and approvals remain valid. An engineer may explicitly migrate one active feature with the temporary tool described in `Tools/feature-state/README.md`. Closed and completed features remain on version 1. The migrator requires a read-only plan and an exact input fingerprint before apply, backs up changed files, and requires approval for remaining work and the new final gate.

The working folder comes from `Tools/setup/project_config.py --project <project-root> get features`. It contains `<FeatureName>_TDD.md`, `_TaskList.md`, `_UseCases.md`, `state.json`, generated `_Progress.md`, reports and diagram sources. Resume with `/resume-work <FeatureName>`; it selects the phase index by `workflow_version`.

### Phase 3 Implementation report

Record the Mermaid scaffold preview outcome in the Implementation report. Include how the preview-generated paths compared with the approved File Plan, who owns the scaffold work, and any unsupported Mermaid constructs. Explicitly record `None` if the preview found no unsupported constructs. If a migrated feature lacks historical preview evidence, record the outcome as `Unavailable`. Use `Skipped` only when there is evidence that the preview was skipped.

### Phase 3 task proposals

Register each task proposal under its `task_Tn_plan` artifact role. The feature preview shows its use-case IDs, task-wide file table, and numbered batch tables. Follow the [task plan format](17_Publishing.md#phase-3-task-plan-artifact).
