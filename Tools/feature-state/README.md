# Feature state

`state.json` in each feature directory is authoritative. The tool generates `<Name>_Progress.md` for human review; edits to that projection are overwritten. Runtime uses Python's standard library only.

Resolve the feature root first (run these examples from the project root; replace `<core>`
with the actual AIAgentCoreRules path):

```bash
features_root=$(python3 <core>/Tools/setup/project_config.py --project . get features)
python3 <core>/Tools/feature-state/feature_state.py list --root "$features_root"
python3 <core>/Tools/feature-state/feature_state.py get "$features_root/Example" --section checkpoint
python3 <core>/Tools/feature-state/feature_state.py create "$features_root/Example"
python3 <core>/Tools/feature-state/feature_state.py checkpoint "$features_root/Example" --revision 1 --payload /tmp/checkpoint.json
```

All mutating commands require the revision returned by `get`. A stale revision fails without writing; re-read the selected feature, reconcile your update, then retry. Writes lock a stable side file, validate the entire state, and atomically replace JSON. Reads never modify state. `render DIR --revision N` repairs the Markdown projection without changing the revision.

`list` returns compact summaries, including legacy active features marked `migration_required`. A malformed feature is isolated as an error entry. `get` omits bulky `legacy_notes` by default; read them only explicitly with `--section legacy_notes` or `--include-legacy`. Mutation responses also omit that preserved text.

## Schema version 1

The state preserves the established feature fields: `feature`, `current_phase`, `status`, `updated_at`, `artifacts`, `sessions`, `sources_of_truth`, `pull_requests`, `batches`, `step_status`, `tdd_sections`, and `checkpoint`. It adds `schema_version`, `revision`, `gates` (ordered handoff objects), `closed` (ordered lifecycle history), `tasks`, `artifact_roles` (feature-relative paths), and `legacy_notes`.

Task objects contain an `id` such as `T1`, a `status` of `todo`, `partial`, or `done`, and optional title/assignee/description fields. Artifact paths cannot be absolute or escape the feature folder. Complete features cannot be reopened or mutated.

Commands accept a JSON payload file:

- `checkpoint`: any of `checkpoint`, `step_status`, `tdd_sections`, `artifacts`, `sessions`, `sources_of_truth`, and active `status`.
- `gate`: `phase_completed`, `gate_confirmed_by`, `next_phase`, and handoff details. The completed phase must match the current phase, the next phase must be its immediate successor, and duplicate gate records are refused. At the final phase of the recorded workflow, omit `next_phase` to complete the feature. Appends the gate and clears checkpoint and step state. Engineer confirmation must already have occurred; the tool cannot verify chat approval.
- `close`: closing `status` and engineer-provided `reason`; appends history without changing checkpoint/gates.
- `reopen`: optional `reason`; only abandoned/superseded/on-hold features can reopen.
- `pr`: `phase` such as `V0` and positive integer `number`.
- `batch`: `task_id` and `value` containing the existing batch fields.
- `task`: `id`, `status`, and any other task fields; merges with the existing task.
- `artifact`: `role` and feature-relative `path`.

## Explicit migration

```bash
python3 <core>/Tools/feature-state/feature_state.py migrate "$features_root/Example"
python3 <core>/Tools/feature-state/feature_state.py migrate "$features_root/Example" --apply --expected-fingerprint <dry-run-fingerprint>
python3 <core>/Tools/feature-state/feature_state.py migrate --root "$features_root"
python3 <core>/Tools/feature-state/feature_state.py migrate --root "$features_root" --apply
```

Without `--apply`, migration performs no writes. A fingerprint allows a single-feature apply to reject changes since the reviewed dry-run. Every apply also rechecks its source snapshot before committing. Project migration processes each feature separately and reports any blocked features.

The importer supports the template's bounded YAML subset rather than general YAML. A single-line flow list or mapping is supported; one wrapped over several lines is not, so join it onto one line. Older TaskList ids such as `{id: 1}` import as `T1`, and a `#` inside a quoted value is kept rather than read as a comment. Unsupported syntax, conflicting TDD/TaskList statuses, multiple progress sources, and escaping comment targets block the feature without writes. Resolve those source ambiguities and rerun. Original progress and sidecars are retained byte-for-byte under `legacy-backup`; full legacy progress text is also retained in `legacy_notes` so custom notes are not discarded.

Feature names must match their containing directory. Existing backup files with different content block migration; they are never silently reused or overwritten.

Legacy document sidecars merge into feature-level `review.json`. Every thread keeps its replies, status, and anchor, receives a unique feature-local ID, and records its original sidecar/ID in `migration_origin`. Paths are rebased to the feature directory. Legacy source sidecars remain untouched. An already migrated feature is skipped; rerunning does not overwrite newer JSON state. If an interrupted migration left `review.json` without `state.json`, migration refuses to overwrite it and requires inspection/recovery.

## Tests

```bash
python3 -m unittest discover -s Tools/feature-state/tests -p 'test_*.py'
```

The resolver honors `SESSION_FEATURES_ROOT`, then `paths.features` in the project's
`ai-agent-core.json`, then the legacy `Assets/GitIgnoreAssets/Features` default. Configuration
changes do not relocate existing features. Move complete feature directories explicitly,
preserving `state.json`, generated Progress Markdown, `review.json`, relative anchors, and
existing Unity `.meta` files. Keep `.feature-state.lock` local and out of Git.

## Link tasks to diagram classes

See [link-diagram-tasks](../link-diagram-tasks/README.md) for the dry run, apply
command, and a before/after progress example.

## TEMPORARY workflow-v2 migration

The temporary tool in this section targets version 2. New features start on version 3.
For one active feature, review a read-only plan, resolve each unresolved item, then apply the
reviewed fingerprint:

```bash
Tools/feature-state/migrate-workflow-v2.sh <project-root> <FeatureName> plan
Tools/feature-state/migrate-workflow-v2.sh <project-root> <FeatureName> apply --expected-fingerprint <value>
```

For an explicitly authorized conversion with unresolved document items, pass `--force` to
`apply`. The output and `state.json` retain those items under `workflow_migration.unresolved_items`
for later review. The fingerprint, backups, and other migration safeguards still apply.

Apply rejects changed inputs, ambiguous conversion, completed/closed features, and repeat
migration. It backs up each changed file under `workflow-v1-backup` and writes state and
its generated Progress projection in one apply. Existing gates, reports, sessions, tasks,
PRs, and approvals remain history; the current version-2 phase still needs its own gate.
If an interrupted apply leaves `.workflow-v2-pending`, run the same launcher with `rollback`
to restore its backups, then run `plan` again.
Remove this temporary tool once no active version-1 features need migration.


## Explicit workflow-v2 to workflow-v3 migration

Use `/migrate-feature-workflow <FeatureName>` or the CLI:

```bash
python3 <core>/Tools/feature-state/migrate_workflow_v3.py plan <feature-dir>
python3 <core>/Tools/feature-state/migrate_workflow_v3.py apply <feature-dir> --expected-fingerprint <fingerprint>
```

Review and approve the dry run before apply. Only active v2 features are eligible.
V2 Phase 1 and 2 map to v3 Phase 1. Old gates and checkpoints are retained as history.
V2 Phase 3 and 4 preserve their phase and approvals, with v2 provenance. Documents, tasks,
and reports remain available. The tool backs up state and its projection under
`workflow-v2-backup/<fingerprint>`. Use `rollback <feature-dir>` with that script to recover
an interrupted apply, then rerun the plan. Resume with the command matching the agent.


For v3, register a nonempty feature-local phase report before every gate. Gate 1 takes
`gdd_confirmed: true` and a nonblank `gdd_source` in its payload. Gate 2 requires separate
nonempty files registered as `tdd`, `task_list`, and `use_cases`, along with the reviewed
`tdd_sections` decisions listed in the Phase 2 process. Skipped optional sections require
nonblank `optional_section_reasons`. The engineer's explicit gate confirmation approves
the registered evidence. See [Phase 2](../../Processes/CreateFeature/Phase2_DesignPlanning.md).
