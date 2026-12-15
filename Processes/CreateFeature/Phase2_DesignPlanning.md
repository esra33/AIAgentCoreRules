## apply: on-demand — loaded by [[CreateFeature/index-v3]]

# Phase 2 — Design and Planning

## Step 1 — Review TDD sections

Read the confirmed GDD, reconciled Phase 1 discovery report, registered use-case list, Gate 1 handoff, and applicable
rules. Resolve accepted follow-ups before finalizing the design decisions they affect.
Use the TDD template and ChangeClassification to specify the detailed design. Choose
diagram types that explain the design, register diagram sources under their existing roles,
and record a reason when diagrams are inapplicable. Use the full checklist heading as the
`step_status` key for each step.

Review each section with the engineer and record its decision in `tdd_sections`. The listed optional sections may be `not_applicable` with a specific `optional_section_reasons` entry. For `--ignoreOptional true`, propose skips for optional sections only. Explicit GDD or engineer requirements take precedence.

### Section: Objective

Confirm goals and boundaries from the GDD.

### Section: Architecture

Specify components, contracts, dependencies, and the File Plan.

#### Section: Architecture Diagrams

Optional. Use diagrams where the design needs them.

### Section: Best Practices

Record design decisions that implement applicable project rules. Explicitly test the proposed
architecture against the host project's Hard Rules and Non-Negotiables (state-stack, resource
lifecycle, threading, and similar project-specific constraints) and log a named risk for any
the design touches — a silent pivot away from a rule conflict discovered only during
implementation is a gap in this review step, not a design win to credit later.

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

## Step 2 — Register the plan and obtain approval

Generate and register `<Feature>_TDD.md` and `<Feature>_TaskList.md` as `tdd` and `task_list`. Refine the registered `use_cases` document in place, preserving existing scenario IDs and finalizing each scenario's inputs and preconditions, action, expected outcome, and unit or integration classification. If resuming from a Gate 1 handoff that predates the use-case list, build and register it using Phase 1 Step 5. Mirror the categories in the TDD and link relevant scenario IDs from task rows. Keep stable task IDs aligned with the Development Plan and state tasks. State owns task progress.

Confirm every GDD requirement ID carried from Phase 1 maps to at least one task row; record any
unmapped requirement as an explicit follow-up with an owner rather than a silent gap.

Write `<Feature>_DesignPlanning.md` with decisions tied to discovery evidence, implementation and test plans, and owned follow-ups. Register it for `2_design_and_planning`. Resolve blockers before presenting the TDD, TaskList, UseCases, and section decisions for Gate 2. Record explicit approval and hand off to `3_implementation`. External publication is optional and follows ExternalDocPass when requested.
