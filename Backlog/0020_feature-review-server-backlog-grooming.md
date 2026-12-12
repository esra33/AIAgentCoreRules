# Feature Review server backlog grooming

- **Priority:** Medium
- **Effort:** Large
- **Lane:** large_task
- **Depends on:** none
- **Status:** Open

## Problem

We should add a way for a developer to add features to the feature review server Home
tab/Backlog, archive existing features, or explore already archived features to return to
active status.

A similar mechanism to what the Dashboard backlog uses to add new backlog items or remove
items.

Confirmed against the live tools: the "feature review server" is `Tools/doc-review/project_server.py`
(`project_tabs()`, `project_server.py:74-110`) rendering the Home tab's "Active features" list from
`feature_state.list_features(root)` — closed features are already excluded by default
(`feature_state.py:167,196`: `list_features(..., include_closed=False)`), and `--include-closed`
already exists to surface them. Close/reopen are **not new operations** — `feature_state.py`'s
`update_state()` already implements both (`close` validates a status from `CLOSED =
{"complete", "abandoned", "superseded", "on_hold"}` plus a required reason, `:369-376`; `reopen`
refuses a `complete` feature, `:374`) and are already exposed today as the CLI-only, picker-gated
skills `Skills/close-feature` and `Skills/reopen-feature` — governed in
`Tools/governance/capabilities.json` as `kind: "explicit-write"`, with the picker ("the engineer
confirms the status through the picker every time") as the human-judgment gate. There is no
equivalent "create a brand-new feature" primitive anywhere: `feature_state.create_state()`
(`:260`) only writes an empty `state.json` skeleton — the actual feature intake (naming, GDD,
Phase 1 discovery) is `Processes/CreateFeature/index-v3.md`'s interactive `/feature <Name>` flow,
which cannot be collapsed into a single server-side call.

The Dashboard's precedent (`Tools/dashboard/dashboard_server.py` + `backlog_view.py`) is: a
same-origin-checked POST route per action (`/api/create-backlog-item`, `/api/disregard-backlog`,
`/api/remove-backlog`, `dashboard_server.py:309-367`), a client-side dialog for the "add" form
(`backlog_view.ADD_DIALOG`), and a two-step confirm for destructive actions (Disregard sets status
to Skipped; Remove is only allowed on an already-disregarded item and still asks `confirm()`
client-side, `Tools/dashboard/static/review_ui.js:87-134`). No equivalent routes, buttons, or
dialogs exist today on `project_server.py`'s Home tab — `review_server.py`'s
`build_page(..., extra_header_actions)` parameter (`:1364`) is defined but still unused for this,
same gap `Backlog/0013` already found for a different button.

## Build

- Add a "Create feature" control to the Home tab (`project_tabs()`'s `rows` list,
  `project_server.py:98-109`) that prompts for a feature name and spawns an agent session
  running `/feature <Name>`, reusing the existing spawn primitives
  (`Tools/session-lifecycle/resume_launch.py`'s `build_command`/`spawn_terminal`, the same
  pattern `resume_launch.resume_feature`/`resume_task` already use from
  `project_server.py:268-291`) rather than inventing a server-side feature-creation path — the
  real intake/discovery work stays interactive in the spawned session, not in the UI.
- Add an "Archive" control per active feature row. On click, open a client-side status picker
  (mirroring `close-feature`'s AskUserQuestion choices: abandoned/superseded/on_hold/complete,
  plus a required reason) before calling a new POST route, e.g. `/api/close-feature`, which
  calls `feature_state.update_state(feature_dir, "close", {"status": ..., "reason": ...},
  expected_revision)` — do not reimplement the close logic, call the existing tool function.
  Preserve the skill's invariant that a status/reason is always explicitly chosen, never
  inferred or defaulted, by requiring both fields before the request is sent.
- Add an "Archived features" section to the Home tab, built from
  `feature_state.list_features(root, include_closed=True)` filtered to the closed set, each row
  showing its last closing status/reason (from `state["closed"]`) and a "Restore" button.
- Add a new POST route, e.g. `/api/reopen-feature`, calling `feature_state.update_state(feature_dir,
  "reopen", {"reason": ...}, expected_revision)` — refuse (surface the tool's own `StateError`)
  when the feature's status is `complete`, matching `reopen-feature`'s existing refusal rule.
- Follow `project_server.py:232-267`'s existing POST-route pattern (`do_POST` path dispatch,
  JSON body read, `(ValueError, TypeError, KeyError, RuntimeError, OSError)` caught and returned
  as `{'error': ...}` with status 400) for all three new routes; do not add the
  Host/Origin/Content-Length checks `dashboard_server.py` uses for its own routes, since
  `project_server.py`'s existing routes (`_handle_resume_feature` et al.) don't follow that
  pattern either — stay consistent with the file you're extending, not the other file in the
  Problem's analogy.
- Add rows to `Tools/governance/capabilities.json` for the three new routes/buttons: `kind:
  "explicit-write"` for close/reopen (mirroring the existing `close-feature`/`reopen-feature`
  skill rows — the UI path carries the same human-judgment gate the CLI skill names, just
  surfaced as a required picker/field instead of an AskUserQuestion prompt), and classify the
  "create feature" spawn the same way `Backlog/0013`'s republish-session spawn was classified.
- Wire the new buttons through `build_page`'s long-unused `extra_header_actions` parameter
  (`review_server.py:1364`) or directly into `project_tabs()`'s Home markup, whichever keeps the
  feature list and action controls in the same table row rather than a separate header region.

## Acceptance criteria

- Clicking "Create feature" on the Home tab and supplying a name spawns an agent session that
  starts `Processes/CreateFeature/index-v3.md`'s `/feature <Name>` flow, without the preview
  server itself writing any `state.json` or feature-folder content.
- Clicking "Archive" on an active feature without first choosing a status and reason does not
  send a request; choosing both and confirming calls `/api/close-feature`, after which that
  feature disappears from the "Active features" list (`list_features(..., include_closed=False)`
  excludes it) and appears in the new "Archived features" section with the chosen status and
  reason.
- Attempting to close a feature that is already `complete` is refused with the tool's existing
  error, surfaced in the UI rather than silently ignored.
- Clicking "Restore" on an `abandoned`, `superseded`, or `on_hold` feature in the "Archived
  features" section moves it back to "Active features"; clicking it on a `complete` feature is
  refused (`reopen-feature`'s existing rule), with the refusal reason shown in the UI.
- `Tools/governance/capabilities.json` has new rows for the create/close/reopen routes, each
  with an accurate `kind` and `human_judgment` description.
- `Tools/doc-review`'s existing test suite still passes, plus new tests covering the three new
  POST routes (success, the complete-feature refusal path, and malformed-body handling).
