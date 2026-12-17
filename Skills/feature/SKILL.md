---
name: feature
description: Start the full gated CreateFeature process (GDD intake and discovery, design and planning, implementation, verification and learning) for a named feature. Use when the engineer runs /feature <Name> or accepts an investigation's recommendation to build.
argument-hint: "<FeatureName> [path to GDD] [--ignoreOptional true]"
---

# Feature

## Authoritative feature state

Read `Processes/FeatureState.md` for the shared tool contract. `state.json` is authoritative;
Progress Markdown is generated. All legacy references below to editing progress mean tool
operations, never direct Markdown/JSON edits. Use focused `get`, revision-checked mutations,
and explicit migration for legacy features. Preserve engineer approval gates.


Create with `python3 <state-tool> create <feature-directory>`; then use checkpoint to record the current session and initial intake state. Refuse to restart when either state.json or legacy Progress Markdown already exists.


Paths are relative to the AIAgentCoreRules root (the parent of the `Rules/` folder that holds
MetaRouter.md).

```yaml
steps:
  - "Step 0 — start-session. If the tracking block is absent, follow the start-session skill for this agent. Use the resulting script path and session ID. Pass --name to set if the engineer named the session."
  - "Read: Processes/CreateFeature/index-v3.md"
  - "If <working_folder>/state.json or legacy <FeatureName>_Progress.md already exists: read its state (or report explicit migration required), show current_phase and updated_at, offer /resume-work <FeatureName>, and stop — do not restart Phase 1 over existing work."
  - "Create state with the feature-state CLI and record the current session through checkpoint; Progress Markdown is generated."
  - "Set --lane feature, --title and --feature to the feature name, and --phase to current_phase returned by create."
  - "Read Phase1_IntakeDiscovery.md. Pass the supplied GDD path to intake. Preserve --ignoreOptional true as a checkpoint preference for Phase 2 and carry it into the Gate 1 handoff."
```

Load one phase file at a time. Never pass a gate without explicit engineer confirmation, and
record each gate handoff with the state tool before closing the session. Each phase runs in
its own session.

## Feature doc generation in background jobs

When running as a background job, write feature docs only under `$CLAUDE_JOB_DIR/tmp/<Feature>/` from the first write, even if a direct write to the feature folder succeeds. Hand off the final session with one copy command the engineer can run in their own terminal. Do not send shell commands (e.g. `! cp`) in messages to background jobs expecting them to execute — they will not. Offer an explicit command string the engineer can copy and paste, or run the copy operation in the foreground if the engineer explicitly requests it.
