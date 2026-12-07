## apply: on-demand — loaded by [[CreateFeature/index-v3]]

# Phase 2 — Design and Planning

## Step 1 — Reconcile discovery and design

Read the confirmed GDD, the registered Phase 1 discovery report, the Gate 1 handoff, and applicable rules. Use the representative-input review from Gate 1. Resolve any accepted follow-ups that affect the design before finalizing the affected decisions. Reconcile the evidence and close blocking questions before approving contracts, file ownership, integration points, and design. Use the TDD template and ChangeClassification. Choose diagram types that explain the design and register the diagram sources under their existing roles. Record a reason when diagrams are inapplicable.

## Step 2 — Review TDD sections

Review each section with the engineer and record its decision in `tdd_sections`. The listed optional sections may be `not_applicable` with a specific `optional_section_reasons` entry. For `--ignoreOptional true`, propose skips for optional sections only. Explicit GDD or engineer requirements take precedence.

### Section: Objective

Confirm goals and boundaries from the GDD.

### Section: Architecture

Specify components, contracts, dependencies, and the File Plan.

### Section: Best Practices

Record design decisions that implement applicable project rules.

### Section: Related Documentation

Link the approved discovery report and other sources.

### Section: Development Plan — Stage Levels

Group stable T-IDs by stage and map work to use-case IDs.

### Section: Development Plan — Final Touches

Plan validation and integration completion.

### Section: Design and Support Tools

Identify tooling needed to ship and support the feature.

### Section: Risks

Record material risks and mitigations.

### Section: Future Work

Record deferrals and their rationale.

### Section: Architecture Diagrams

Optional. Use diagrams where the design needs them.

### Section: Data Reconciliation Strategy

Optional when persistent data is unaffected.

### Section: CS Strategy

Optional when gifting and CS intervention are out of scope.

### Section: Edge Cases

Optional as a TDD section. Cover relevant scenarios in UseCases.

### Section: CMS Data Pipeline

Optional for features without Airtable or OTA configuration.

### Section: Other Notes

Optional. Record any remaining relevant decisions.

## Step 3 — Register the plan and obtain approval

Generate and register `<Feature>_TDD.md`, `<Feature>_TaskList.md`, and `<Feature>_UseCases.md` as `tdd`, `task_list`, and `use_cases`. Keep stable task IDs aligned with the Development Plan and state tasks. Include scenario IDs, inputs and preconditions, action, expected outcome, and unit or integration classification in UseCases. Mirror categories in the TDD and link relevant task rows. State owns task progress.

Write `<Feature>_DesignPlanning.md` with decisions tied to discovery evidence, implementation and test plans, and owned follow-ups. Register it for `2_design_and_planning`. Resolve blockers before presenting the TDD, TaskList, UseCases, and section decisions for Gate 2. Record explicit approval and hand off to `3_implementation`. External publication is optional and follows ExternalDocPass when requested.
