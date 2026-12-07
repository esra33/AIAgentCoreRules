---
name: migrate-feature-workflow
description: Preview and apply the explicit CreateFeature workflow migration for an active v2 feature moving to v3. Use when the engineer asks to move a named feature to the discovery-before-design workflow.
---

# Migrate Feature Workflow

1. Resolve the named feature inside the host's configured features folder with `Tools/setup/project_config.py --project <project-root> get features`. Confirm its state with `Tools/feature-state/feature_state.py get <feature-dir>`.
2. Run `python3 <core>/Tools/feature-state/migrate_workflow_v3.py plan <feature-dir>`. If the result is already migrated, report its current phase and resume command. For a ready plan, present the old and new phases, the approvals retained as history or carried forward, and which gates still need approval. Features in v2 Phase 1 or 2 resume at v3 Phase 1. Features in v2 Phase 3 or 4 keep their phase.
3. After explicit approval of the plan, run `python3 <core>/Tools/feature-state/migrate_workflow_v3.py apply <feature-dir> --expected-fingerprint <fingerprint>`. If inputs changed, rerun and present the new plan for approval. An interrupted apply has a `rollback` command that restores its state and generated Progress from backup.
4. Verify with `feature_state.py get <feature-dir>`. Report the resulting phase and backup path, then give `/resume-work <FeatureName>` or `$resume-work <FeatureName>` for Codex.
