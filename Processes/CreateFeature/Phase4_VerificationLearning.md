## apply: on-demand — loaded by [[CreateFeature/index]]

# Phase 4 — Verification and Learning

## Step 1 — Verify final feature

Audit all changed files against applicable rules and approved design. Check task and file inventories, use-case outcomes, test results, integration evidence, and unresolved items. Do not infer a pass from absent evidence.

## Step 2 — Compare plan and actual

In `<Feature>_VerificationLearning.md`, compare planned and actual tasks, files, architecture, effort where measured, use cases added/changed/deferred, test coverage, and integration outcomes. Explain material differences. Link measured performance from the LLM Performance tab; state when it has no data. If this comparison produces its own standalone document (e.g. a plan-vs-actual drift report), register it via `artifact` under role `drift_report` so a future `/resume-work` can find it.

## Step 3 — Review learning

Give the same frozen evidence set to five independent read-only reviews, in parallel when available: Discovery Gaps, Missing Patterns, Gotchas and Surprises, Rules Gaps, and Process Gaps. Require citations. Reconcile overlap and contradictions in the report. Record proposed rule or process updates as accepted, deferred, or declined; apply accepted updates through a separate maintenance task. Register the reconciled output via `artifact` under role `review_learning`.

## Step 4 — Report and final gate

Register the final report as `4_verification_learning`, present it to the engineer, and record Gate 4 only after explicit approval. The gate completes the feature.
