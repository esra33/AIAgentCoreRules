# Add "Research More Subjects" button to the AndreaTools — DocumentsAndPlans microserver

- **Priority:** Medium
- **Effort:** Medium
- **Lane:** small_task
- **Status:** Resolved

## Problem

As I progress, I may find some new items I want to investigate or sources I want to review to
learn more. I would like to add a button that opens a new backlog item form (similar to the
backlog one used for the dashboard) and that upon submission opens an AI agent to validate the
input and place it in the right group plus formats it in alignment with the other items.

Confirmed against the live tools: this is a separate repo from AIAgentCoreRules —
`/Users/aramirez/Documents/Projects/AndreaTools/Tools/docs_dashboard.py` (~545 lines, a plain
stdlib `http.server` process, controlled by `docs_dashboard_control.py`/`docs-dashboard-control.sh`,
modeled on this repo's `Tools/dashboard`). It serves one tab per `DocumentsAndPlans/*.md` doc plus
an Action Items tab backed by `action_items.json`, whose entries are grouped by a `section` field
(currently "AI Collaboration & Process Discipline", "Architecture & System Design", "Code
Cleanliness & Maintainability") — this `section` is the "right group" the Problem text refers to.
The required entry shape is `docs_dashboard.py:174`'s `REQUIRED_ITEM_FIELDS`: `id, name, section,
tldr, benefit, industry_example, resources, full_description, done`. It already has one
terminal-spawn agent action (`POST /api/investigate`, `investigate_prompt(item)`, an
`osascript`-based launcher, "discuss, don't implement yet") alongside `GET /`, `GET /api/health`,
and `POST /api/complete` — but no create/add-item route today; that's the gap this item fills.

The "backlog [form] used for the dashboard" is `AIAgentCoreRules/Tools/dashboard/backlog_view.py`:
its `ADD_DIALOG` (lines 121-154) and `create_item()` (lines 58-88) take a raw title + description,
validate Priority/Effort/Lane against fixed tuples, assign the next number (`_next_number()`,
lines 51-55), and write a new `Backlog/NNNN_slug.md`; `dashboard_server.py`'s
`_handle_create_backlog_item` (lines 309-331) is the submission route. The "AI agent to validate
the input and place it in the right group plus formats it" step mirrors
`agent_launch.py:117-130`'s `compliment_backlog()` — it spawns a terminal-based agent session with
a prompt that confirms/corrects the raw item's metadata and reformats it in line with other
Backlog entries (this very file was produced by that exact flow). `docs_dashboard.py`'s own
docstring confirms it deliberately imitates these AIAgentCoreRules UI/launch patterns without
importing across repos, so the equivalent terminal-spawn and prompt-construction code needs its
own local implementation inside AndreaTools, not a cross-repo import.

## Build

- Add a "Research More Subjects" control near the Action Items tab's header that opens a small
  add-dialog capturing just a raw name/title and a free-text description — mirroring
  `backlog_view.ADD_DIALOG`'s minimal intake shape, not the full `REQUIRED_ITEM_FIELDS` set
  (`section`, `tldr`, `benefit`, `industry_example`, `resources` are filled in later by the agent
  pass, not typed by hand at capture time).
- Add a `create_raw_item(...)`-style function in `docs_dashboard.py`, modeled on
  `backlog_view.create_item()` (lines 58-88): validate non-empty name/description, generate a
  unique `id` (same next-number approach as `_next_number()` — scan existing `action_items.json`
  ids, max + 1), and append an entry with the raw description stashed in `full_description`,
  `done: false`, and the remaining required fields left blank/placeholder pending the agent pass.
- Add a `POST /api/add-subject` route (naming to match the microserver's existing
  `/api/complete`/`/api/investigate` convention) that persists the raw item immediately — before
  any agent is spawned — so the entry survives even if the follow-up spawn step fails. Check what
  request-size cap and same-origin validation, if any, `docs_dashboard.py`'s existing POST routes
  apply today, and give this route the same protection rather than leaving it a weaker-validated
  outlier next to `/api/complete`/`/api/investigate`.
- On successful submit, spawn a new agent session using the same terminal-spawn mechanism
  `investigate_item` already uses (its existing `osascript`/launcher code), with a new prompt
  (defined alongside `investigate_prompt`) instructing the agent to: validate the raw name/
  description against the existing DocumentsAndPlans corpus and the three current sections,
  assign the entry to an existing section (or justify a new one), and fill in `tldr`, `benefit`,
  `industry_example`, `resources`, and a cleaned-up `full_description` to match the formatting of
  other `action_items.json` entries.
- The microserver process itself must not perform any classification or formatting inline —
  keep the same "write raw, then hand off to an agent" split that `backlog_view.create_item` +
  `compliment_backlog` use today, just reimplemented locally since AndreaTools does not import
  `resume_launch.py`/`agent_launch.py` across repos.
- Scope this entirely to the AndreaTools repo (`Tools/docs_dashboard.py` and its control
  script/static assets) — no changes to AIAgentCoreRules' own `Tools/dashboard/backlog_view.py`,
  `agent_launch.py`, or `dashboard_server.py` are needed or in scope.

## Acceptance criteria

- Clicking "Research More Subjects" opens a dialog that only asks for a name/title and a
  free-text description — no section, tldr, benefit, industry_example, or resources field is
  required from the person at capture time.
- Submitting writes a new entry to `action_items.json` immediately (visible in the Action Items
  tab on refresh, `done: false`, placeholder/blank enrichment fields) with a unique `id` that does
  not collide with any existing entry — confirmed by adding two subjects back to back.
- The raw entry persists even when the subsequent agent-spawn step fails (e.g. the terminal
  launcher errors) — it is not lost or rolled back.
- Submitting also spawns a terminal-based agent session (same mechanism as the existing
  "Investigate" button) whose prompt asks it to assign the entry to one of the existing sections
  (or justify adding a new one) and fill in the remaining `REQUIRED_ITEM_FIELDS` to match the
  formatting of other `action_items.json` entries.
- The new `/api/add-subject` route enforces the same basic request-size cap and any same-origin
  check already present on `docs_dashboard.py`'s other POST routes.
- No files under AIAgentCoreRules' `Tools/dashboard/` are modified by this change.

## Resolution

Implemented entirely in `AndreaTools/Tools/docs_dashboard.py` (545 → 712 lines) — no other file
in either repo was touched.

- Added `PENDING_SECTION` ("Unsorted -- pending triage"), `_subject_id()` (slug-of-name with a
  `-2`/`-3`… disambiguator — matched the real id format found in `action_items.json`, which is
  slugs like `live-logging-habit`, not the numeric ids the Build note assumed) and
  `create_raw_item()`, which validates non-empty name/description and appends a `REQUIRED_ITEM_FIELDS`-
  only entry (enrichment fields blank, `done: false`) via the same read/modify/atomic-`.tmp`-replace
  shape as `set_item_done()`.
- Added `add_subject_prompt()` (modeled on `investigate_prompt()`) and `add_subject()`, which calls
  `create_raw_item()` first, then best-effort calls the existing `_spawn_terminal()` with a new
  `claude` prompt asking the agent to assign the item to one of the *current non-placeholder*
  sections (or justify a new one) and fill in `tldr`/`benefit`/`industry_example`/`resources`/
  `full_description`. A spawn failure is caught and returned as `spawn_error` in the response
  instead of raising, so `create_raw_item()`'s write is never rolled back.
- Added the `POST /api/add-subject` route to `do_POST`'s existing dispatch, reusing its current
  `0 < length <= 4096` size cap unchanged. `docs_dashboard.py` has no same-origin/Host check on any
  of its existing POST routes (`/api/complete`, `/api/investigate`) today, so none was added here —
  that keeps the new route at parity with its siblings rather than over- or under-protecting it.
- Added a "+ Research More Subjects" button and a `<dialog>` (name + free-text description only,
  mirroring `backlog_view.ADD_DIALOG`'s minimal-intake shape) above the Action Items list, plus
  matching `PAGE_CSS`/`PAGE_JS` to open it, submit to `/api/add-subject`, re-render the list from
  the response, and surface `spawn_error` inline without closing the dialog on a spawn failure.

Verified (no sibling test suite exists for this tool) against a scratch copy of the real
`action_items.json` (never the original): empty name/description rejected; two subjects added
back-to-back got distinct ids and both persisted with the required fields and placeholder section;
a mocked `_spawn_terminal` failure still left the item persisted with `spawn_error` set; a
successful spawn's prompt listed only the three real sections, never the `PENDING_SECTION`
placeholder (caught and fixed a bug where a second pending item would otherwise leak the
placeholder into the classification prompt); `render_page()` renders the new button/dialog; and a
live in-process HTTP server confirmed `/api/add-subject` returns 200 and spawns, an oversized body
is rejected with 400, and an unknown route still 404s.
