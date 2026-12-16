# Blackboard

An append-only, lock-free JSONL log so parallel chunks of the same task — separate Claude Code
sessions, each possibly running its own subagents — can post findings/status/questions/blockers
to each other and read the stream back. Modeled directly on
`Tools/governance/audit.py`'s write pattern (`os.open(O_WRONLY|O_CREAT|O_APPEND)` + one
`os.write()` per line, atomic without locking). Deliberately **not** modeled on
`Tools/feature-state/feature_state.py`'s revision+flock document — that machinery exists because
a feature's `state.json` has mutable fields multiple writers race to update in place; a
blackboard only ever appends, so there's nothing to race over.

See `Processes/BugFix.md`'s optional `4c_parallel_chunks` step for when to reach for this.

## Visualization

Two read-only views, scoped differently:

- **Machine-wide** — `Tools/dashboard/dashboard_server.py`'s "Blackboards" tab
  (`Tools/dashboard/blackboards_view.py`), aggregated across every project registered in
  `~/.dashboard_config/projects.json` (the same registry `sessions_view.py`'s Sessions tab uses).
- **Project-scoped** — the per-project feature-review preview server
  (`Tools/doc-review/project_server.py`)'s "Blackboards" tab
  (`Tools/doc-review/blackboard_view.py`), showing only that one served project's boards.

## Files

- `blackboard.py` — the CLI and the importable functions (`create_blackboard`, `post_entry`,
  `read_entries`, `list_blackboards`, `close_blackboard`). Project-root resolution reuses
  `Tools/setup/project_root.py`'s `find_project_root` (the main checkout shared by every
  worktree) — the same choice `session_lifecycle.reports_root()` makes, so a blackboard created
  from any chunk's session lands in the same `GitIgnoreReports/` tree regardless of that chunk's
  cwd or which worktree it's in.
- `tests/test_blackboard.py` — unit tests, always against an explicit `project=` tempdir, never
  the real checkout's `GitIgnoreReports/Blackboards/`.

## On-disk layout

```
<project>/GitIgnoreReports/Blackboards/<blackboard-id>/
  meta.json   # id, description, created_by, created_at, status
  log.jsonl   # one JSON object per line: time, chunk, kind, text, ref?
```

`kind` is one of `finding`, `status`, `question`, `blocker`, `commit` (the last one reserved for
entries that reference a commit in an optional git-backed shared scratch workspace — not part of
this tool; see the design doc this shipped from for that evaluation).

## CLI

```bash
python3 Tools/blackboard/blackboard.py create --id DT-20793 --chunk chunk-a --description "repro + fix"
python3 Tools/blackboard/blackboard.py post --id DT-20793 --chunk chunk-a --kind finding --text "Repro confirmed in Foo.cs:42"
python3 Tools/blackboard/blackboard.py read --id DT-20793 [--chunk ...] [--kind ...] [--since <iso8601>] [--limit 200]
python3 Tools/blackboard/blackboard.py list
python3 Tools/blackboard/blackboard.py close --id DT-20793
```

Every command takes `--project <path>` to target a specific host project explicitly; otherwise
it resolves the current working checkout the same way `session_lifecycle.py` does. The id is an
explicit, engineer-chosen identifier (e.g. a ticket id) — never derived from a session id, since
separate sessions don't share one.

`create` refuses an existing blackboard unless `--allow-existing` is passed, since the id is
shared across independent sessions and a silent overwrite by a second chunk racing to "create"
it first would lose the original description/creator.

## Running the tests

```bash
python3 -m unittest discover -s Tools/blackboard/tests -p 'test_*.py'
```
