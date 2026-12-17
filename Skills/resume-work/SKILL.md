---
name: resume-work
description: Resume an in-progress CreateFeature from its <FeatureName>_Progress.md - reload the current phase file, its rules and artifacts, restate where work stopped, and continue after the engineer confirms. With no name, lists the active features and lets the engineer pick one. Optionally name a specific task to prioritize (the feature-tracker preview server's per-task Resume button does this). Use when the engineer runs /resume-work [FeatureName] or asks to pick up / continue a feature from a previous session.
argument-hint: "[FeatureName] [— focus on task <id>[: <title>]]"
---

# Resume Work

## Authoritative feature state

Read `Processes/FeatureState.md` for the shared tool contract. `state.json` is authoritative;
Progress Markdown is generated. All legacy references below to editing progress mean tool
operations, never direct Markdown/JSON edits. Use focused `get`, revision-checked mutations,
and explicit migration for legacy features. Preserve engineer approval gates.


Read state through the tool (header fields, checkpoint, gates, sources and artifacts), register this session through checkpoint, then retain the explicit restate-and-confirm step. Read comments with `doc_review.py comments <feature-directory>` even if no server is currently running.


Named `resume-work`, not `resume`, so it does not collide with the built-in `/resume` command.

Paths are relative to the AIAgentCoreRules root (the parent of the `Rules/` folder that holds
MetaRouter.md). Load files with Read, not shell `cat`, so the router trace records them.

## Step 1 — Find the feature

```yaml
steps:
  - "Step 0 — start-session. If the tracking block is absent, follow the start-session skill for this agent. Use the resulting script path and session ID. Pass --name to set if the engineer named the session."
  - "If $ARGUMENTS contains \" — focus on task \": the feature name is everything before it; the remainder is \"<task id>\" or \"<task id>: <title>\", naming a task to prioritize. Keep following Step 2 as current_phase requires — a focus request does not skip phase/gate work or jump past a task the checkpoint hasn't reached — but once state loads, check that task's own status and surface it first in Step 3's restated summary (e.g. 'requested focus: T7 - some title, currently todo') so the engineer can confirm or redirect."
  - "Else if $ARGUMENTS names a feature: progress file is <working_folder>/<FeatureName>_Progress.md (features path from project_config.py)."
  - "If $ARGUMENTS is empty: pick one (below), then continue this step with the chosen feature — do not stop after the list."
  - "If state.json is absent but legacy Progress exists, report explicit migration required and stop; if neither exists, offer /feature <FeatureName> and stop."
  - "Run: python3 <lifecycle script> set --lane feature --title \"<FeatureName>\" --feature \"<FeatureName>\" --phase <current_phase>"
  - "This session is for current_phase only (one session per phase). If the session already holds work for another feature or phase, suggest starting a fresh one."
  - "Add the current session folder name to `sessions` in the progress file."
```

### Picking a feature when no name was given

```yaml
pick:
  - "Run: python3 <lifecycle script> features --json   # same list as /active-features, newest first"
  - "Empty list: say no features are in progress, offer /feature <Name>, and stop."
  - "Otherwise ask with the host's choice prompt (AskUserQuestion in Claude Code; a numbered list elsewhere). One option per feature, newest first, at most 4: label = feature, description = '<phase_label> · <status> · next: <next, shortened>'."
  - "More than 4 features: print the full list (as /active-features shows it) above the prompt, offer the 4 newest, and say the engineer can type any other name via Other."
  - "Wait for the choice. A typed name that matches no listed feature is handled by the 'file does not exist' step."
```

## Step 2 — Reload

```yaml
reload:
  - "Read workflow_version from state.json first. Read Processes/CreateFeature/index-v3.md for version 3, index.md for version 2, or legacy-index.md for version 1 (including a missing version). Select the phase file from that index; never infer a phase from its number alone."
  - "Codex handoff: use the host’s native Codex workflow. Open a fresh Codex conversation in the same checkout and send $resume-work <FeatureName>. Claude model aliases and the Claude model-switch prompt below apply only in Claude Code."
  - "Claude Code model check, before reading anything else: find current_phase's recommended_model in the phases table just read, and compare it to the model this session is actually running as (stated in your own context, e.g. 'Sonnet 5' -> alias sonnet). If they match, continue silently. If they differ, stop here and ask the engineer (AskUserQuestion, header 'Model'): first option 'Switch — run `claude --model <recommended_model> \"/resume-work <FeatureName>\"` in a new session' (the recommended choice), second option 'Continue here on <this session's current model>'. Proceed only after they answer — do not default to continuing on a mismatched (often pricier) model."
  - "Read: the selected feature state through the tool; use focused sections where possible."
  - "Read: the phase file for current_phase."
  - "Read: the rule files named by the selected phase. For Phase 2 and 3, use Phase2_Discovery.md's load_rules list. For Phase 4 and later, defer the rule loads to the phase file's own re-read step (Phase 4 already re-reads CodingStandards and ArchitecturalPrinciples before its first file)."
  - "For version 3, resume Phase 1 from its GDD source and checkpoint. Phase 2 reloads the Gate 1 GDD source, registered discovery report, and current draft artifacts. Phase 3 reloads the Gate 2 handoff, design report, and registered TDD, task_list, and use_cases; a migrated feature may use its preserved v2 report and approvals. Phase 4 reloads the implementation report and evidence. Treat historical migration gates as context."
  - "In version 3 Phase 1, reuse current discovery results and dispatch unfinished or invalidated reviews in parallel using the Phase 1 model guidance. Reconcile only once all three reviews are complete."
  - "For versions 1 and 2, read the artifacts named in the selected phase file. Skip ones it does not use."
  - "During implementation, task still in its Task Table Proposal stage (checkpoint.in_flight/next names a task with no batch plan yet): read that task's persisted table via artifact_roles[\"task_<id>_plan\"] (the path in state.json) instead of re-deriving it from the TDD design — the table already exists verbatim in that file."
  - "Check the host's SystemIndex for an entry matching the system this feature lives in (not just the feature's own Discovery/Architecture docs) — read it too if one exists. A feature's own docs cover what changed; the SystemIndex entry covers the system's standing gotchas and may be stale, in which case propose updating it at /end-session."
  - "Checkpoint lists files in `done`: confirm they exist on disk (one ls / codeindex query). Do not re-read their bodies unless the next step needs them."
  - "External `sources_of_truth` entries (e.g. the Confluence TDD) are NOT fetched on resume — local first: the feature folder (TDD, diagrams, review.json via the doc-review preview) is the working copy, and external pages are publish targets. List each entry with its recorded version as 'not checked (local-first)'. Check drift only when the engineer asks (e.g. 'check Confluence') or the next step is an [[ExternalDocPass]] publish or review pass — then use the host doc-conventions file's cheap drift check, and read the new version only if it is newer and the current phase works from it."
  - "Doc-review comments: run `python3 <core>/Tools/doc-review/doc_review.py comments <feature-directory>` and list open/ready threads under drift. Feature comments are independent of the running server and selected tab. Do not wait to be told a comment exists."
```

## Step 3 — Restate and confirm

Present, then wait for the engineer:

```yaml
resume_summary:
  feature:           ""
  phase:             ""      # current_phase and its gate from index.md
  gates_passed:      []      # phase names only
  done_this_phase:   []
  in_flight:         ""
  next:              ""
  pending_decisions: []
  drift:             []      # anything that disagrees with the progress file: missing or extra files, git changes since updated_at, a source_of_truth at a newer version
```

**Do not continue until the engineer confirms.** If they correct the summary, update the
Checkpoint first, then continue from the corrected `next`.
