## apply: on-demand — loaded by [[CreateFeature/index-v3]]

# Phase 1 — Intake and Discovery

## Step 1 — Confirm the GDD

Read the engineer's GDD or help them establish one. Confirm its source and revision, intended behavior, owning systems, constraints, and acceptance criteria with the engineer. Record the source in checkpoint context for resume and register a local GDD under the `gdd` artifact role when available.

## Step 2 — Inspect systems and representative inputs

Read the applicable host system entries, rules, and the actual code, data, and tooling the feature would extend. Inspect representative inputs for each relevant path or provider. Cite file, line, and input evidence for observed behavior, contracts, constraints, integration points, contradictions, and missing sources. Record questions and mark blockers with owners. Preserve evidence needed to choose components, contracts, and diagrams in Phase 2.

## Step 3 — Register findings and obtain approval

Write `<Feature>_IntakeDiscovery.md` with the confirmed GDD source, scope, evidence, findings, and open questions. Register it with `phase-report` for `1_intake_and_discovery`. Resolve missing evidence that prevents approval of the scope or findings. Carry design questions into Phase 2.

## Step 4 — Review representative inputs at Gate 1

After preparing and registering the report, present the GDD, scope, findings, and input coverage
for Gate 1. For each relevant input path or provider, identify the sample checked, what it
verified, and any missing evidence. Resolve gaps that block approval of scope or findings.
For a gap the engineer explicitly accepts for follow-up, record it in the gate handoff with an
owner and the design decision it affects. If no representative input applies, record why.

After explicit approval, record the standard gate payload plus `gdd_confirmed: true` and `gdd_source` identifying the confirmed GDD. Hand off to `2_design_and_planning` using `/resume-work <FeatureName>`.
