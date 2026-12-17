# Convert the server feature-review to project dashboard

- **Priority:** Medium
- **Effort:** Large
- **Lane:** large_task
- **Depends on:** none
- **Status:** Open

## Problem
Basically the feature-review server is growing to allow for more use cases and beyond the scope of single feature tracking. 

As it grows and evolves it makes more sense to redesign it as a project dashboard where feature inspection and management is but one element.

Confirmed against the live tooling: "the feature-review server" is `Tools/doc-review/project_server.py`
(452 lines, `serve_project()`), started per host project by `preview-control.sh`/`preview_control.py`
and by `Tools/dashboard/dashboard_server.py`'s own **Feature Review** button
(`_handle_feature_review`, lines 341-352). Its `project_tabs()` (line 74) already flattens three
different scopes into one tab bar: a project-wide "Home" list of active features (lines 86-114), a
project-wide "Doc Drift" tab (line 173), and the per-feature `TITLES`/`ROLES` tabs (Plan, TDD, GDD,
diagrams, LLM Performance — lines 34-35) that only make sense once a feature is selected. `do_POST`
(lines 242-420) has grown further still: resume-feature, republish, resume-task, complete-task,
resync-doc/resync-all-docs, resolve-drift, and Phase-3 batch-launch actions — several of these
(doc-drift resolution, republish) are project-wide or cross-feature operations bolted onto what is
nominally a single-feature view, which is exactly the "beyond the scope of single feature tracking"
the Problem names.

This repo already has the pattern the Problem is asking for, just attached to the wrong process:
`Tools/dashboard/dashboard_server.py`'s `SECTIONS` tuple (line 45) is a real multi-section project
dashboard — one top-level tab per `*_view.py` module (Rules, Processes, Skills, Sessions, Retros,
Backlog, Tools manual, Governance, Graph) — but it is a framework-rooted singleton: one process,
always this checkout (`Tools/dashboard/dashboard_projects.py`'s own docstring). `project_server.py`
is the opposite shape: one process per *host project* (`serve_project(project, ...)`), which is
exactly why it was never just folded into `dashboard_server.py` outright. Converting it into "a
project dashboard" means generalizing the dashboard's section-bar pattern onto project_server.py's
own per-project process, not merging the two processes into one.

Also directly relevant: `Tools/dashboard/backlog_core.py` (114 lines) already exists as the
dependency-free, `repo_root`-generic split of `backlog_view.py`'s file-format logic
(`read_item`/`create_item`/`disregard_item`/`remove_item`, `repo_root` passed as a plain argument) —
the groundwork [[0039]] describes building has already landed on disk even though 0039 itself is
still `Status: Open`. That means a project-scoped Backlog section can import `backlog_core.py`
directly (same-repo import, no port) rather than reimplementing the format logic, the same "same-repo
case" 0039's own Build section describes.

## Build

- Restructure `project_server.py`'s tab bar into named top-level sections instead of one flat list
  built entirely inside `project_tabs()`: a "Feature" section holding today's per-feature Plan/TDD/
  GDD/diagram/Performance tabs (`TITLES`/`ROLES`, lines 34-35) plus the feature picker (today's
  "Home" list, lines 86-114), scoped to whichever feature is selected — and separate project-wide
  sections that do not require a feature to be selected first. Pull the already project-wide "Doc
  Drift" tab (line 173) out as the first of these.
- Add a project-scoped Backlog section that imports `Tools/dashboard/backlog_core.py` directly
  (same-repo import; no reimplementation) against the served project's own `Backlog/` directory.
  `Tools/setup/project_config.py`'s `DEFAULT_PATHS` (line ~19) has no `backlog` key yet — default to
  `<project>/Backlog` for this pass rather than adding config plumbing, unless a served project
  already stores its backlog elsewhere. A read-only list/detail view is an acceptable first cut;
  create/disregard/remove routes should reuse the same `Host`/`Origin`/`Content-Type` same-origin
  check `dashboard_server.py`'s existing backlog routes use (lines ~289-294) if added, rather than
  being a weaker-validated outlier.
- Decide, and state in this item's Resolution, the relationship between the two servers going
  forward: keep `dashboard_server.py`'s **Feature Review** button (lines 58-78, 341-352) opening
  `project_server.py` as a separate process/browser tab — now showing this fuller per-project view
  instead of a single-feature one — since a true single-process merge would require making
  `dashboard_server.py` itself not framework-rooted, which is out of scope here unless explicitly
  chosen.
- Resolve the naming collision this creates: this repo already has something called "the dashboard"
  (`Tools/dashboard/dashboard_server.py`, see its `README.md`). Pick a distinct name for
  `project_server.py`'s broadened identity (e.g. "project view") and use it consistently in code
  comments, the Feature Review button's label/handler names, and docs — do not call both things "the
  dashboard" without qualification.
- Update `Skills/start-preview-server/SKILL.md` (step 4 currently reports a flat fixed-tab list:
  "Home, Plan, TDD, GDD, Class Diagram, Flow Diagram, LLM Performance") and `Tools/dashboard/README.md`'s
  "Feature Review button" section to describe the new section layout.
- Add or extend tests in `Tools/doc-review/tests/test_project_server.py` covering the new section
  structure (project-wide sections render without a feature selected; per-feature tabs still require
  one) and the Backlog section's list/detail rendering.

## Acceptance criteria

- Opening `project_server.py`'s URL with no `feature` query param shows the project-wide sections
  (active-features list, Doc Drift, Backlog) without error; the per-feature Plan/TDD/GDD/diagram/
  Performance tabs remain scoped to whichever feature is selected and do not leak project-wide
  content into them, or vice versa.
- A Backlog section lists every `Backlog/*.md` item under the served project's Backlog directory,
  using `backlog_core.py` directly, with each item's title, Priority, and Status matching its
  metadata-line format.
- `dashboard_server.py`'s Feature Review button (or its renamed equivalent) still opens a working
  project view end to end against a real feature directory, verified live the way [[0026]]'s own
  resolution verified the original button.
- `Skills/start-preview-server/SKILL.md` and `Tools/dashboard/README.md` describe the new section
  layout accurately; the skill's step 4 no longer describes a single flat fixed-tab list if the
  layout is no longer one.
- `python3 -m unittest discover -s Tools/doc-review/tests -p 'test_*.py'` and
  `python3 -m unittest discover -s Tools/dashboard/tests -p 'test_*.py'` both pass, including the new
  section-structure and Backlog-section tests.
- `Tools/dashboard/dashboard_server.py`'s own existing Backlog tab (built on the same
  `backlog_core.py`) behaves identically after this change — confirmed by the existing dashboard
  test suite passing unchanged.
