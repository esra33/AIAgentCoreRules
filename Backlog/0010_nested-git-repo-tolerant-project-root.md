# 0010 — Tolerate nested git repos under gitignored asset directories

- **Priority:** Medium
- **Effort:** Small
- **Lane:** bug_fix
- **Depends on:** none

## Problem

`Tools/setup/project_root.py`'s `find_project_root()`/`find_working_root()` resolve "the
project" via `git rev-parse --git-common-dir`/`--show-toplevel` from a given start path,
falling back to the nearest ancestor holding `CLAUDE.md` only when git finds nothing. Git
stops at the *nearest* ancestor `.git` — so a second, independent git repo initialized
inside a project's gitignored asset tree (e.g. `Assets/GitIgnoreAssets/Features/.git`, set
up locally to track feature-doc history separately from the main project) silently becomes
"the project" for every path under it, even though it has no `CLAUDE.md` of its own and the
real host project (with its `CLAUDE.md`) sits further up.

Confirmed concretely in TripleMatch3D: a `GameProgressSaveSlim` feature under
`Assets/GitIgnoreAssets/Features/GameProgressSaveSlim` resolved `find_project_root()` to
`Assets/GitIgnoreAssets/Features` instead of the TripleMatch3D checkout, once a local-only
git repo was initialized there ("Initial push to local git to better track changes and
history", no remote). That broke `Tools/doc-review/perf_view.py`'s `find_reports_root()` —
it looked for `GitIgnoreReports/Sessions` under the wrong root and came up empty, even
though the real session data was present and untouched under the actual project root.

## Build

- `find_project_root()`/`find_working_root()` in `Tools/setup/project_root.py`: when the
  git-based root found from `start` does not itself contain `CLAUDE.md`, keep walking
  upward for an ancestor that does, and prefer that one — `CLAUDE.md` is already this
  framework's own project-root marker (`find_marker_root()`), so a nested repo without one
  should never outrank an ancestor that has it.
- Confirm during implementation whether this should special-case known gitignored asset
  directories (`GitIgnoreAssets`, `GitIgnoreReports`, `GitIgnore*Externals`) specifically,
  or whether the CLAUDE.md-preference rule above is general enough to cover it without a
  hardcoded directory list.
- Add a fixture to `Tools/session-lifecycle/tests/test_roots.py` reproducing the scenario:
  a feature directory under a gitignored asset tree that itself holds an independent,
  remote-less nested git repo.

## Acceptance criteria

- `find_project_root()` called from inside a directory under a gitignored asset tree that
  has its own independent nested `.git` still resolves to the real host project root (the
  nearest ancestor with `CLAUDE.md`), not the nested repo.
- `perf_view.find_reports_root()` finds the correct, existing `GitIgnoreReports/Sessions`
  under that scenario instead of returning `None`.
- `Tools/session-lifecycle/tests/test_roots.py` passes unchanged plus the new fixture.
