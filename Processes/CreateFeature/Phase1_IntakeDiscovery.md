## apply: on-demand — loaded by [[CreateFeature/index-v3]]

# Phase 1 — Intake and Discovery

The lead locates the supplied GDD or works with the engineer to establish a draft, then gives
all three workers the same GDD source and revision, provisional scope, and checkout context.
Launch Steps 1–3 together as independent read-only subagent jobs. Use Haiku in Claude Code
and Luna in Codex. If the named model is unavailable, use the lowest-cost model the current
agent exposes for delegation. If delegation is unavailable, the lead performs the three
reviews and records that fallback in the checkpoint.

Workers return evidence and questions to the lead. The lead owns state updates, report
registration, and engineer decisions. Record each result and its evidence in checkpoint
context. Use the full checklist heading as the `step_status` key and preserve the other
entries on each update. On resume, reuse results that still match the GDD revision and scope.
Clear stale completion entries, including reconciliation and the use-case list when their inputs change, and
launch unfinished or invalidated reviews together. Wait for all three reviews to return
before starting Step 4.

## Step 1 — Review the GDD
<!-- progress: parallel -->

Check the GDD's source and revision, intended behavior, owning systems, constraints, and
acceptance criteria — read the GDD document itself, not a prior report's summary of it. List
every discrete, numbered requirement (for example a GDD section ID) so each can be checked
against a task later. Return the provisional scope, ambiguities, and decisions that need
engineer confirmation.

## Step 2 — Inspect affected systems
<!-- progress: parallel -->

Read applicable host system entries and rules, and inspect the actual code, data, and tooling
the feature would extend. Return file and line evidence for behavior, contracts, constraints,
file ownership, and integration points. Flag contradictions and missing sources.

## Step 3 — Review representative inputs
<!-- progress: parallel -->

Independently inspect representative inputs for each relevant path or provider. Return the
samples checked, what they verified, and any coverage gaps. If no representative input
applies, explain why.

## Step 4 — Reconcile discovery and design
<!-- progress: after-parallel -->

Use all three results to reconcile the GDD with the observed behavior, contracts, file
ownership, integration points, and design constraints. Confirm the GDD source, revision, and
scope with the engineer. If confirmation changes scope or assumptions, refresh the affected
reviews before closing this step. Resolve blockers to approving the scope or findings. Record
unresolved design questions with owners and the decisions they affect.

Record the confirmed source in checkpoint context and register a local GDD as `gdd` when
available. Write `<Feature>_IntakeDiscovery.md` with the confirmed source, scope, reconciled
evidence, findings, representative input coverage, the GDD's requirement list by ID, and open
questions. Register it with `phase-report` for `1_intake_and_discovery`.

## Step 5 — Build the feature use-case list
<!-- progress: after-previous -->

Use the confirmed GDD and reconciled discovery evidence to enumerate the feature's main
flows, relevant boundary and failure cases, and integration scenarios. Group the scenarios
by category in `<Feature>_UseCases.md` and register the document as `use_cases`. Give each
testable permutation a stable ID, inputs and preconditions, an action, an expected outcome,
and a provisional classification of `unit` or `integration`. Record unresolved scenarios
or classifications as follow-ups with owners.

Before presenting Gate 1, update the registered `<Feature>_IntakeDiscovery.md` with a
**Use Cases** section. Include the categorized scenarios from `<Feature>_UseCases.md`
with the same IDs, inputs and preconditions, actions, expected outcomes, and provisional
test classifications. Include open follow-ups with their owners and link to the registered
use-case document. The report captures the Gate 1 list. Phase 2 refines and approves the
registered use-case document for the Phase 3 V0 test skeleton.

## Gate 1 — Approve intake and discovery

Present the GDD, scope, registered report, representative input coverage, and use-case list. Record each
gap the engineer explicitly accepts in the gate handoff with its owner and the design
decision it affects. After explicit approval, record the standard gate payload plus
`gdd_confirmed: true` and `gdd_source` identifying the confirmed GDD. Hand off to
`2_design_and_planning` using `/resume-work <FeatureName>`.
