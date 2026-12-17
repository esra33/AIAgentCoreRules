# 0042 — Cross-session blackboard for parallel work chunks

- **Priority:** Medium
- **Effort:** Large
- **Lane:** large_task
- **Depends on:** none (grew out of [[0035]]'s investigation — that item investigated intra-model
  communication generally and concluded `feature_state.py` was a mature, schema-locked blackboard
  with no gap for this specific scenario; this item is the follow-up that fills it)
- **Status:** Checkpoint — Phases 1-4 implemented and tested; Phase 5 explicitly deferred (see
  Resolution below)

## Problem

Splitting a bug-fix (e.g. ticket DT-20793) into chunks that run somewhat in parallel as
**separate Claude Code sessions** (each of which may itself also run subagents) has no way for
those chunks to exchange findings mid-flight. `Processes/BugFix.md` was strictly linear with no
coordination primitive. `Tools/feature-state/feature_state.py` is a textbook blackboard but is
schema-locked to CreateFeature features (`schema_version`/`workflow_version`/`feature`-name/
`tasks`/`gates` all required by `validate_state`) and cannot be reused as-is.

Also requested: visualizing the blackboard in two places — a machine-wide view on the repo-wide
dashboard, and a project-scoped view on the per-project feature-review preview server.

A secondary idea was raised for evaluation (not unconditional build): a git-backed shared scratch
workspace for larger shared documents, using git history/diff/revert for coordination and
recovery between chunk contributions.

## Build

### Phase 1 — Core blackboard CLI (DONE)

- `Tools/blackboard/blackboard.py` — append-only JSONL log, modeled on
  `Tools/governance/audit.py`'s lock-free `os.open(O_APPEND)` + single `os.write()` pattern, NOT
  on `feature_state.py`'s revision+flock document (unneeded coordination overhead for a
  post-and-read stream). Functions: `create_blackboard`, `post_entry`, `read_entries`,
  `list_blackboards`, `close_blackboard`, plus a `main()` CLI.
- On-disk layout: `<project>/GitIgnoreReports/Blackboards/<id>/{meta.json,log.jsonl}`.
- `Tools/blackboard/tests/test_blackboard.py` — 20 tests, all passing.
- `Tools/blackboard/README.md`.
- `Tools/governance/capabilities.json` row: `blackboard.blackboard`, `kind: "deterministic"`.

### Phase 2 — Process documentation (DONE)

- `Processes/BugFix.md` — new optional `4c_parallel_chunks` step, placed after `4b_fresh_session`:
  create one blackboard keyed to the ticket, each chunk posts findings/status/blockers, the
  orchestrating session reads the full log before closing/merging (step 8).

### Phase 3 — Dashboard visualization, machine-wide (DONE)

- `Tools/dashboard/blackboards_view.py` — aggregates across every project
  `dashboard_projects.known_roots()` returns (the same registry `sessions_view.py`'s Sessions tab
  uses), capped `MAX_BOARDS=50` / `MAX_ENTRIES_PER_BOARD=20`.
- Wired into `Tools/dashboard/dashboard_server.py`'s `SECTIONS` tuple as `('Blackboards',
  blackboards_view)`.
- `capabilities.json` row: `dashboard.blackboards_view`, `kind: "deterministic"`.

### Phase 4 — Project-review visualization, project-scoped (DONE)

- `Tools/doc-review/blackboard_view.py` — `build_model(project)` / `watched_paths(project)`,
  capped `MAX_ENTRIES_PER_BOARD=200`.
- Wired into all 6 `Tools/doc-review/review_server.py` dispatch points (`_tab_source`,
  `_tab_mtime`, `_mtime_key`, `_panel_html`, plus `BLACKBOARD_CSS`/`BLACKBOARD_SCRIPT` template
  plumbing and the `build_page()` `.format()` call site) and a new client-side
  `renderBlackboard(id, src)` JS function.
- `Tools/doc-review/project_server.py`'s `project_tabs()` gained an optional `project=None` param
  (existing ~15 call sites that omit it are unaffected); its one real call site
  (`ProjectHandler._context()`) now passes `project=self.project`.
- `capabilities.json` row: `doc-review.blackboard_view`, `kind: "deterministic"`.
- `Tools/doc-review/tests/test_page_contract.py`'s `IN_REPO_TOOL_MODULES` allowlist extended with
  `"blackboard"` (that test enforces every `Tools/doc-review/*.py` file imports only stdlib or an
  explicitly verified in-repo module).
- Two new tests in `Tools/doc-review/tests/test_project_server.py`:
  `test_blackboards_tab_omitted_without_project`, `test_blackboards_tab_added_when_project_passed`.

### Phase 5 — Git-backed shared scratch workspace (NOT STARTED — deferred, needs a decision)

Evaluated for utility/viability, not built. See Resolution below for the full writeup; summary:
**viable, but only if the workspace lives entirely outside any host project's checkout** (git
root resolution precedent: `Backlog/0010_nested-git-repo-tolerant-project-root.md`, a real,
still-unmerged item on branch `worktree-resume-button-query-path-fix` commit `1026e3f` — a nested
`.git` inside a host checkout silently hijacks `project_root.py`'s nearest-ancestor resolution.
Do not wikilink this as the number 0010: on this branch that number is already a different,
unrelated item, `0010_no-gameobject-unit-test-governance.md` — reference the unmerged item only
by its filename and commit above until the branches reconcile and it gets a free number here).
Design sketch (from the approved plan, not yet implemented):

```python
# Tools/blackboard/blackboard.py additions
WORKSPACE_CONFIG_DIR_NAME = "blackboard_workspaces"   # under ~/.dashboard_config/

def workspace_root(project: Path, blackboard_id: str) -> Path:
    # ~/.dashboard_config/blackboard_workspaces/<sha256(project.resolve())[:12]>/<blackboard-id>/
def workspace_init(blackboard_id, project=None) -> dict:      # mkdir -p; `git init` if needed
def workspace_chunk_dir(blackboard_id, chunk, project=None) -> Path:   # workspace_root/<chunk>/
def git_commit_with_retry(workspace, message, max_attempts=5, base_delay_s=0.5) -> dict:
    # retry only on "index.lock"/"Unable to create ... exists" in stderr, exponential backoff+jitter
def workspace_commit(blackboard_id, chunk, message, project=None) -> dict:
    # commits the chunk's own subdir, then post_entry(..., kind="commit", ref=f"{path}@{sha}")
```

CLI: `workspace init --id`, `workspace commit --id --chunk --message`, `workspace path --id`.

## Acceptance criteria

- `python3 -m unittest discover -s Tools/blackboard/tests -p 'test_*.py'` passes. **(met)**
- `python3 -m unittest discover -s Tools/doc-review/tests -p 'test_*.py'` passes with no new
  failures versus the pre-existing baseline. **(met — verified by diffing against a `git stash`
  baseline: both before and after show exactly the same 2 pre-existing, unrelated failures
  (`test_progress_includes_task_selection_and_batch_review_renderers`,
  `test_staticPage_hasNoStaticOrApiReference`), neither touching blackboard code)**
- `python3 Tools/setup/validate_capabilities.py` reports no blackboard-related MISSING rows.
  **(met — the validator still exits 1, but only for 9 pre-existing unrelated files that predate
  this work; confirmed via `git log` that they were last touched in an older, unrelated commit)**
- From two separate terminals/sessions in the same host project, `create` one blackboard and
  `post` from each; `read` shows both entries in order, filterable by chunk/kind. **(met via CLI
  smoke test and unit tests — not re-verified with two literal live terminals)**
- Dashboard's "Blackboards" tab shows a board under its owning project; a project-review server's
  own "Blackboards" tab shows only that project's boards. **(met at the model/render level —
  `blackboards_view.render_html()` and `blackboard_view.build_model()` both smoke-tested against
  tempdir fixtures; not re-verified by actually starting either server and clicking the tab in a
  browser, since this environment has none)**
- If Phase 5 is built: the two-terminal `workspace commit` sequence succeeds without data loss,
  and `kind="commit"` entries appear in both visualizations' feeds. **(not applicable — Phase 5
  not built)**

## Resolution — checkpoint, not closed (2026-12-16)

**Phases 1-4 are implemented, tested, and merged into this working tree (uncommitted — see
"For a follow-up agent" below). Phase 5 is deferred, pending an explicit decision to build it.**

### What's built and where

See the Build section above — every file listed there exists and its own test suite passes.
Full implementation plan (more detail than fits here, including exact line-number citations used
while wiring `review_server.py`'s 6 touch points): `/Users/aramirez/.claude/plans/lets-dig-into-this-wild-sparrow.md`.

### Phase 5 evaluation (what was asked for, delivered as analysis not code)

The engineer explicitly asked to "evaluate the utility and viability" of a git-backed shared
scratch workspace before building it. Conclusion: **viable as a v1, with real, documented risk,
not zero-risk.**

- **Utility:** genuine gap the JSONL feed doesn't cover — large documents (a shared repro script,
  a partial patch, a design doc draft) don't belong as findings-feed text, and git gives free
  diff/revert/history for exactly the "something went wrong, let me see what changed" recovery
  case the engineer named.
- **Viability condition:** the workspace must live entirely **outside** any host project's git
  checkout. `Backlog/0010_nested-git-repo-tolerant-project-root.md` (unmerged, branch
  `worktree-resume-button-query-path-fix`, commit `1026e3f` — not reachable from this branch, and
  not the same item as this branch's own `0010`) documents a real, previously-hit bug: a nested
  `.git` created *inside* a host project's checkout — even under a gitignored path — silently
  hijacks `Tools/setup/project_root.py`'s nearest-ancestor-`.git` resolution and breaks
  session-data lookups elsewhere in the repo. A workspace at
  `~/.dashboard_config/blackboard_workspaces/<project-hash>/<blackboard-id>/` avoids this
  entirely by construction.
- **Known unsolved risks, left open by the design sketch above, not full-proofed:**
  - `.git/index.lock` is repo-wide, not per-subdirectory. A retry-with-backoff wrapper reduces
    failure *rate* from near-simultaneous commits across different chunk subdirs; it does not
    eliminate contention. Only diff/merge-conflict risk is reduced by each chunk owning its own
    subdir.
  - No cleanup/GC story for `~/.dashboard_config/blackboard_workspaces/` — unmanaged disk growth
    over time. A `workspace prune` follow-up was deferred rather than speculatively built.
  - Concurrent-process `index.lock` contention is inherently flaky to unit test; the plan's
    verification for this phase was manual (two terminals), never automated.
  - Not registered in `dashboard_projects.known_roots()` or surfaced in either visualization tab
    — only its `kind="commit"` JSONL entries (already covered by the existing feed rendering)
    would be visualized; browsing the actual git history stays a manual `git log`/`git diff` step.

### For a follow-up agent picking this up

1. **Nothing is committed yet.** `git status` will show modified: `Backlog/0035...md` (pre-existing,
   unrelated — do not touch), `Processes/BugFix.md`, `Tools/dashboard/dashboard_server.py`,
   `Tools/doc-review/project_server.py`, `Tools/doc-review/review_server.py`,
   `Tools/doc-review/tests/test_page_contract.py`, `Tools/governance/capabilities.json`; and new:
   `Tools/blackboard/` (whole dir), `Tools/dashboard/blackboards_view.py`,
   `Tools/doc-review/blackboard_view.py`. Review the diff, then commit (the engineer has not yet
   asked for a commit — confirm before creating one, per this repo's own publish-work gating).
2. **Live-verify the two visualization tabs in an actual browser** — this session never started
   either server interactively (no browser available here). Start
   `python3 Tools/dashboard/dashboard_server.py` and a project's
   `python3 Tools/doc-review/project_server.py`, confirm the "Blackboards" tab renders and
   live-updates on a `blackboard.py post` from another terminal.
3. **Phase 5 decision:** the engineer deferred it explicitly (chose "stop here" when asked after
   Phase 4 landed) rather than declining it outright. Re-raise it only if a real parallel-chunk
   session surfaces a concrete need for shared large documents — don't build it speculatively.
4. Once the above is done and the engineer is satisfied, flip this item's Status to Resolved and
   fold this checkpoint note into a proper Resolution section (keep the Phase 5 evaluation --
   that's a permanent decision record, not a TODO to delete).
