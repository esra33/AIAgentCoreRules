# CreateFeature process audit — 2026-11-28

## Recommendation

Adopt a four-phase workflow for **new** features: Intake, Discovery + Design, Implementation, and Verification + Learning. Keep existing features on the eight-phase workflow until they finish or are explicitly migrated. This removes duplicate handoffs while retaining one design approval before code and one final approval after verification.

| Current phase | Proposed home | Reason |
| --- | --- | --- |
| 1 Intake | 1 Intake | Add optional-section policy, categorized use cases, and standard V0. |
| 2 Discovery + 3 Design | 2 Discovery + Design | One evidence-gathering pass, one TDD reconciliation, one report and gate. |
| 4 Implementation | 3 Implementation | Include registration, generators, compile checks, and test execution as work is implemented. |
| 5 Unit Tests | V0 scaffolds + implementation-stage completion | Keep JSON, behavior, and boundary coverage as tasks; remove the separate phase. |
| 6 Integration | Implementation | Keep the concrete integration checklist and evidence, but complete it during the relevant implementation task. |
| 7 Verification + 8 Retrospective | 4 Verification + Learning | Compare plan to actual, audit, run five parallel evidence reviews, publish one report. Performance remains in the LLM Performance tab. |

## Findings and design details

### 1. Discovery and Design are already one logical pass

Discovery currently produces a report and a gate, then Design reads that report, updates the TDD, produces another report, and asks for another gate. Design explicitly allows its empty delta to close in the Discovery session. Sources: `Processes/CreateFeature/Phase2_Discovery.md`, `Processes/CreateFeature/Phase3_Design.md`, `Processes/CreateFeature/index.md`.

Use one orchestrated pass after Intake approval. The main agent loads the TDD and applicable rules, partitions independent surveys by system or dependency, and starts read-only subagents concurrently when delegation is available. Each worker returns files and line references, contracts, integration points, contradictions, and missing source. The main agent deduplicates findings, checks cross-system claims, resolves design decisions, updates the TDD, task list, use cases, and diagrams, then writes one Discovery + Design report. A nonempty missing-source list or unresolved design question blocks its single gate. The main agent owns all writes and gate presentation. When subagents are unavailable, the same checklist runs sequentially.

### 2. Optional TDD sections need an explicit policy and recorded omissions

The template already labels Edge Cases, CMS Data Pipeline, and Other Notes optional, yet Intake says to address every TDD section and makes Final Touches and several work-specific tasks mandatory. Data Reconciliation and CS Strategy cannot be blank. Sources: `Processes/Templates/TDD_Template.md`, `Processes/CreateFeature/Phase1_Intake.md`.

Mark genuinely conditional sections in the template with `[Optional]` and a one-line applicability rule. Keep Objective, Architecture, Use Cases, Development Plan, Risks, Future Work, and Versions required. Make work-specific sections such as Data Reconciliation, CS Strategy, CMS Data Pipeline, BI calls, gifting, and backport conditional on the feature/project. For `feature <Name> [GDD] --ignoreOptional true`, default to `false`; when `true`, skip only sections marked optional and record each omission as `not_applicable` with its reason in authoritative feature state. An explicit GDD requirement or engineer request overrides the skip. This avoids a silent loss of scope and lets the Progress tab show skipped sections accurately. The current `tdd_sections` state accepts only `drafting` and `approved`, so the schema, validation, and preview reader must change together.

### 3. Use cases need a canonical, testable representation

Intake already gives use cases category letters and stable IDs, and File Plan / Development Plan rows already have an optional `Use Cases` column. The TDD does not embed the list, and the UseCases format lacks test inputs and expected outcomes. Sources: `Processes/CreateFeature/Phase1_Intake.md`, `Processes/Templates/TDD_Template.md`.

Keep `<Feature>_UseCases.md` as the canonical list. Add a TDD `Use Cases` section with one collapsible `<details>` block per category and stable IDs in every row; generate or synchronize it from the canonical list during Intake and design reconciliation. Add **Related Use Case** to the implementation task table/proposal; use IDs and allow blank for infrastructure work. Retain the existing File Plan and Development Plan `Use Cases` columns so traceability has one vocabulary. Each testable permutation needs an ID or sub-ID, inputs/preconditions, action, expected outcome, and classification (`unit` or `integration`). A prose scenario alone is insufficient to generate a deterministic test.

### 4. V0 can scaffold code and tests, with a clear evidence boundary

`Tools/mermaid-graph/mermaid-graph.sh scaffold` already previews and applies Unity C# scaffolds from a Mermaid class diagram. It supports a limited declaration subset; constructors, properties, generics, dependency arrows, and existing-type gaps need manual follow-up. Source: `Tools/mermaid-graph/README.md`.

Standard V0 tasks:

1. Preview the scaffold from the approved class diagram, review generated paths against the TDD File Plan, then apply it. Record unsupported constructs and generated-file ownership. Run only after the combined design gate, because this writes code.
2. Create one unit-test class per use-case category and one test per **unit-testable permutation**. Tests may initially fail or be marked pending until the implementation task completes; V0 completion means the fixtures and expected outcomes are traceable, not that unimplemented behavior passes. Move integration permutations to a collapsible `Future Work — Integration Tests` section with IDs, target environment, and reason for deferral. Do not mislabel unit tests with real external dependencies.

### 5. Replace the test phase with an implementation completion checklist

Keep three Final Touches categories: **JSON Deserialization Tests**, **Behavior Tests**, and **Boundary Tests**. JSON tests remain distinct because they target serialized Config fields. Behavior and boundary are coverage views over the use-case tests created in V0: each case/permutation may satisfy either or both. Maintain a coverage matrix from use-case ID to test method and category. Add a separate boundary test only when no existing permutation tests that boundary. This avoids duplicate tests while preserving edge coverage. Run tests and host compile checks during implementation; record actual results, including any Unity Test Runner result supplied by the engineer. Sources: `Processes/CreateFeature/Phase5_UnitTests.md`, `Processes/CreateFeature/Phase4_Implementation.md`.

### 6. Integration stays as a checklist, within Implementation

Current Phase 6 has useful concrete checklist semantics, evidence notes, and manual Editor checks. Its state command is restricted to `6_integration`. Move the checklist under the relevant implementation task, and update that restriction and the Progress view. A registration or generated parser is complete only when its check and compile evidence are recorded. Do not infer a pass for an Editor action the agent could not observe. Sources: `Processes/CreateFeature/Phase6_Integration.md`, `Tools/feature-state/feature_state.py`, `Tools/doc-review/progress_view.py`.

### 7. The final report should measure divergence and carry qualitative learning

Current Phase 7 reports compliance and a file summary; it does **not** compare planned files, tasks, effort, or use-case coverage with actual results. Current Phase 8 contains the five requested gap reviews plus session benchmarking and a separate report/gate. Sources: `Processes/CreateFeature/Phase7_Verification.md`, `Processes/CreateFeature/Phase8_Retrospective.md`.

Add a plan-versus-actual table to the final report: planned and actual tasks/files, architecture changes, estimated and actual effort where measured, use cases added/changed/deferred, test coverage, integration results, and reasons for material divergence. Run five independent read-only reviews concurrently: Discovery Gaps, Missing Patterns, Gotchas and Surprises, Rules Gaps, Process Gaps. Give each the same frozen evidence set and require citations. The main agent verifies overlaps, resolves contradictions, and writes the single report. The LLM Performance tab supplies measured token/session data; link to it and summarize only performance facts needed to explain divergence. If the tab lacks data, state that rather than estimating a measured value.

The final gate approves completion and records which proposed process/rule updates are accepted, deferred, or declined. Accepted updates can be applied through a separate maintenance task so the feature's completion is not held open by unrelated documentation edits.

## Migration and implementation dependency

This is a workflow-version change, not a Markdown-only edit. `feature_state.py` hardcodes eight numbered phases and successor gates; `progress_view.py`, `/resume-work`, `/end-session`, project report tabs, documentation, and tests assume the same keys. In-flight `state.json` files may contain any of the old keys. Sources: `Tools/feature-state/feature_state.py`, `Tools/doc-review/progress_view.py`, `Processes/CreateFeature/index.md`.

Implement a `workflow_version` for new feature state and an ordered transition table per version. Preserve legacy version 1 validation, reports, gates, and resume behavior. New features use version 2 and the four phase keys; migrate an existing feature only with an explicit mapping and a dry-run report. Update the index and phase files, feature and resume skills, state validation, Progress and report tabs, session phase models, documentation, and fixtures in one coordinated change. Validate both a new version-2 feature through all gates and an in-flight version-1 feature continuing unchanged.

## Scope of this audit

This report records the proposed workflow and affected code. It does not change the active CreateFeature process or migrate feature state.
