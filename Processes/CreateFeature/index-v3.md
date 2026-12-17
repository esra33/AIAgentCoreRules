## apply: on-demand — loaded by [[MetaRouter]]

# Create Feature — workflow version 3

New features use this workflow. Version 2 uses [index.md](index.md). Version 1, including state with no workflow version, uses [legacy-index.md](legacy-index.md). Read [FeatureState](../FeatureState.md) before state mutations. Load one phase at a time, record the engineer's explicit gate approval, and hand off to a fresh session with `/resume-work <FeatureName>`.

```yaml
phases:
  1_intake_and_discovery:
    file: ./Phase1_IntakeDiscovery.md
    gate: Confirmed GDD, feature scope, and discovery findings approved
    recommended_model: sonnet
  2_design_and_planning:
    file: ./Phase2_DesignPlanning.md
    gate: TDD, task list, use cases, and section decisions approved before implementation
    recommended_model: sonnet
  3_implementation:
    file: ./Phase3_Implementation.md
    gate: Implementation, test coverage, and integration checklist approved
    recommended_model: sonnet
  4_verification_learning:
    file: ./Phase4_VerificationLearning.md
    gate: Final report and accepted learning decisions approved
    recommended_model: sonnet
```

Register each report with `phase-report` and the current phase key. Each gate needs the registered report, `phase_completed: "Phase N — Name"`, `gate_confirmed_by`, and the exact `next_phase` above. The final gate omits `next_phase`. Before recording approval, present the report, decisions, and any remaining items with owners. The next session reloads the approved report and artifacts from state.

A later stage of a completed feature (e.g. <Name>V1) gets its own folder and a delta TDD that links the parent TDD and covers only what changes.

Phase 1 registers the feature use-case list. Phase 2 refines it for Gate 2 approval, and Phase 3 uses it to build the V0 test skeleton. Implementation and V0 scaffold work begin after Gate 2. Phase 3 completes behavior, boundary, JSON deserialization where applicable, and integration checks. Phase 4 compares planned and actual work and links measured LLM performance data.

## Working Across Sessions

A feature can be closed with `/close-feature <Name> [reason]` (status picker: abandoned, superseded, on_hold, or complete; reason appended to a `## Closed history` section) and reopened with `/reopen-feature [Name]` (not complete). Closed features are hidden from `/active-features`; `session_lifecycle.py features --closed` lists the reopenable ones.
