# Feature review server startup failed

- **Priority:** Medium
- **Effort:** Medium
- **Lane:** small_task
- **Status:** Resolved

## Problem
Preview startup failed; see /Users/aramirez/Documents/Projects/TripleMatch3D/.doc-review/server.log

## Resolution

Root cause: TripleMatch3D's `ai-agent-core.json` lists `documentation_roots` entries under
`GitIgnoredExternals/TripleMatchAiMetaData/...`. That folder is, by the project's own
`GitIgnoredExternals`/`GitIgnoreExternals` convention (`Tools/setup/project_root.py`), a symlink
to a separate repo checkout entirely (`TripleMatchAiMetaData`, outside the TripleMatch3D project
root). `project_config.validate_path` resolved every documentation root through its symlinks and
rejected any path whose resolved target fell outside the project root, so it treated this
intentional, already-established layer-symlink pattern as a path-escape attack and crashed
`serve_project` on startup.

Fix (`Tools/setup/project_config.py`): `validate_path` now recognizes a documentation path whose
first component is `GitIgnoredExternals` or `GitIgnoreExternals` (matching `project_root.py`'s
`EXTERNALS` convention) and exempts only that path from the containment/escape check, while still
validating the usual shape rules (no `..`, not absolute, no file-where-a-directory-is-expected
along the way). Paths that escape the project through an arbitrary, non-externals symlink are
still rejected — the existing `test_reject_symlink_escape_and_file_target` regression test still
passes unchanged.

Verification: `python3 -m unittest test_project_config` passes (one pre-existing, unrelated
failure in `test_worktree_config_is_local_when_cli_discovers_project`, caused by a local global
gitignore rule matching `ai-agent-core.json`; confirmed pre-existing by reproducing it against the
unmodified file via `git stash`). Reproduced the original crash and confirmed the fix resolves it
by calling `project_config.load_config`/`resolve_documentation_roots` directly against the real
TripleMatch3D project (read-only). Started the feature-review server for real
(`doc_review.py serve-project /Users/aramirez/Documents/Projects/TripleMatch3D --port 8731`) and
got HTTP 200 instead of the traceback in `server.log`.

No C# changed, so `/audit` and `typecheck.py` were skipped per SmallTask's 6_verify.
