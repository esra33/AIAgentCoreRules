# 0014 — Add a "compile meta retro" button to the dashboard's Retros tab

- **Priority:** Medium
- **Effort:** Large
- **Lane:** large_task
- **Depends on:** none
- **Status:** Resolved

## Problem

We should add to the dashboard micro server on the retros tab, a button that triggers a meta
review where we feed it all the reviews that have open items and creates a single consolidated
meta review where we remove duplicates, point conflicting notes and that we can run into a
single agentic pass where each note gets delegated to a sub agent.

Confirmed against the live tools: the Retros tab is `Tools/dashboard/retros_view.py`, rendered
inside `Tools/dashboard/dashboard_server.py` (`('Retros', retros_view)` at
`dashboard_server.py:45`). Today it only lists sessions that have a `retro.md`, newest first,
capped to `sessions_view.MAX_SESSIONS` (50), each with a pending/open count from
`Tools/session-lifecycle/retro_page.py:statuses()`. Clicking into one shows that single session's
`retro.html`, whose "Implement" / "Implement all (N open)" buttons already call
`POST /api/implement` (`dashboard_server.py:198-199,265-287`), which spawns **one terminal per
proposal** via `Tools/dashboard/agent_launch.py:implement_proposal`/`implement_all` — a thin
wrapper over `Tools/session-lifecycle/resume_launch.py`'s `build_command`/`spawn_terminal`. That
mechanism is per-session and per-proposal; it does not read across sessions, dedupe near-duplicate
proposals, flag ones that contradict each other, or run as a single orchestrated pass.

This is a different, narrower thing from the existing `/generate-meta-review` command
(`Processes/MetaReview.md`), which already has a "check every retro's proposals, mark
Landed/Open/Skipped/Superseded" step (`MetaReview.md` step `6_follow_through`) — but that process
is a full periodic session-cost-and-process audit (quantitative token report, hooks log,
repo-state checks) run by the engineer over a time window, with the engineer picking ticket order
afterward. This item wants a push-button, proposal-only version: gather every **currently open**
retro proposal across sessions, consolidate/dedupe/flag-conflicts, and hand each surviving note to
a subagent to implement in one pass — without a full token-cost review attached. The two should
stay distinct: this button's prompt must point at `retro_page.py`'s proposal format directly, not
re-invoke `MetaReview.md`.

Also relevant: `Tools/dashboard/dashboard_projects.py:known_roots()` already aggregates
`GitIgnoreReports/Sessions` across every registered project, not just the current repo — the same
cross-project reach `agent_launch.session_folder()` uses today to resolve a single folder name.
A cross-session compile needs that same reach, but **not** `sessions_view.MAX_SESSIONS`'s 50-session
cap, which exists only to keep the Retros *table* short — a compile pass must not silently miss an
open proposal in session 51.

## Build

- Follow the same spawn-a-scoped-session precedent `Backlog/0013` already establishes for
  one-click dashboard actions: the dashboard process itself has no agentic loop, so the new
  button cannot do the dedupe/conflict/delegation work inline. It spawns a single agent session
  (`resume_launch.py`'s `build_command`/`spawn_terminal`, same as `agent_launch.implement_backlog`/
  `compliment_backlog`) whose prompt is the compile job end to end; the dashboard server itself
  never performs the consolidation or writes any retro.md.
- Add an uncapped, cross-project collector — e.g. `agent_launch.py:open_proposals_all()` — that
  walks every root from `dashboard_projects.known_roots(repo_root)`, lists every `retro.md` under
  each root's `GitIgnoreReports/Sessions` (no `MAX_SESSIONS` truncation), and returns the pending
  items from `retro_page.statuses()` per session, each tagged with its project root and folder
  name so the spawned session can locate and re-mark the right file later. Reuse
  `retros_view.retro_rows()`'s iteration shape but do not call it directly (it is capped and
  single-root).
- Build the compile prompt from that list: one line per open proposal
  (`project · folder · #n · file · change · why`), plus the mark command for each
  (`retro_page.mark_command`, already used by `agent_launch.proposal_prompt`). Instruct the
  spawned session to (a) write a consolidated report — same output convention as
  `Processes/MetaReview.md`'s `GitIgnoreReports/MetaReviews/` sibling directory, but a distinct
  filename pattern (e.g. `<date>_MetaRetroCompile.md`) so it is never confused with a
  `/generate-meta-review` run — grouping proposals, merging near-duplicates, and calling out any
  two proposals that touch the same file/rule with contradictory changes as a flagged conflict
  (not auto-resolved); (b) for every surviving, non-conflicting proposal, delegate the actual
  implementation to a subagent (the `Agent` tool, one per proposal or small independent batch, per
  `[[MetaRouter]]`'s `[DELEGATE]` guidance) rather than implementing serially itself; (c) after each
  subagent finishes, mark that proposal's source retro.md via the existing
  `session_lifecycle.py retro --mark` command (a duplicate proposal across two retros gets marked
  in both, with a note pointing at the other); (d) leave a flagged-conflict proposal `pending` with
  a note explaining the conflict rather than guessing which side to keep.
- Pin the spawned session's model the same way `Backlog/0013` specifies for its own spawn: the
  cheap tier from `resume_launch.MODELS`/`resolve_launch` fixed at spawn time, not inherited —
  though note this job fans out to subagents itself, so the *orchestrating* session being on a
  cheap tier does not make the delegated implementation work cheap; say so in the prompt so the
  spawned session doesn't under-provision its own subagents' models.
- Add the button to `retros_view.render_html()`'s `<h2>Retros (%d)</h2>` header (mirrors
  `review_server.py`'s `extra_header_actions` precedent `Backlog/0013` points at, but this tab has
  no such hook yet — add one, or a plain adjacent button, whichever is less code) and a new
  `POST /api/compile-meta-retro` route in `dashboard_server.py` alongside the existing
  `/api/implement`/`/api/implement-backlog` handlers (`dashboard_server.py:198-213`), following
  `_handle_implement_backlog`'s shape (`:289-305`): no required parameters, just trigger the spawn
  and return `{agent, model}`.
- Update `Tools/governance/capabilities.json`'s existing `dashboard.agent_launch` row
  (`kind: "explicit-write"`, currently scoped to "launching a new terminal... against this
  specific retro proposal (or all pending ones)") to also cover the new compile action, since it
  lives in the same file — note in its `human_judgment` that this one spans every registered
  project's open proposals in a single pass, a materially larger blast radius than one session's
  proposals, so the gate should read as "is it warranted to let a single pass touch every open
  proposal across every project right now," not just one session's.
- Do not change `Processes/MetaReview.md`'s own `6_follow_through` step or its command surface —
  the two tools read the same `retro_page.py` data but serve different cadences (periodic,
  engineer-run, cost-aware vs. on-demand, button-triggered, proposal-only) and should stay two
  code paths, not merged into one.

## Acceptance criteria

- Clicking the new button on the Retros tab spawns one agent session (confirmed via the same
  `spawn_terminal` mechanism `/api/implement-backlog` already uses) without the engineer
  re-typing a prompt, and the dashboard server process makes no retro.md edits itself.
- The spawned session's input covers every `retro.md` with at least one pending proposal across
  every root in `dashboard_projects.known_roots()`, including a project with more than 50
  sessions and including a session past `sessions_view.MAX_SESSIONS`'s cutoff in that project's
  own Retros table — verified by seeding a 51st session with an open proposal and confirming it
  appears in the compiled report.
- Two open proposals in different sessions proposing the same change are merged into one entry in
  the consolidated report rather than appearing twice, and two open proposals that make
  contradictory changes to the same file/rule are flagged as conflicting rather than silently
  resolved one way.
- Each non-conflicting proposal is delegated to its own subagent call rather than implemented
  serially by the orchestrating session itself; a flagged conflict is left `pending` with a note
  explaining the conflict instead of being marked `applied`.
- A proposal marked `applied` by this pass has its retro.md's `## Applied` line set via
  `session_lifecycle.py retro --mark`, identical to what a manual "Implement" click would write —
  confirmed by diffing the retro.md before and after.
- The consolidated report lands under `GitIgnoreReports/MetaReviews/` with a filename distinct
  from `/generate-meta-review`'s own `<date>_MetaReview.html`/`_Tickets.md` outputs, and running
  `/generate-meta-review` afterward still works unchanged — its `6_follow_through` step is
  untouched by this change.
- `Tools/governance/capabilities.json`'s `dashboard.agent_launch` row's `human_judgment` reflects
  the new cross-project action; `Tools/dashboard/tests/test_dashboard_views.py` gains coverage
  for the new collector function and the new route, and the existing suite still passes.

## Resolution

Built exactly as planned: full plan at
`GitIgnoreReports/Sessions/2026-12-14_1735_large-task_01f0fd3c/plan.md`. Implemented in a layer-repo
worktree (`agent/0014-compile-meta-retro`), landed into `feature/work` at `b28b3b0`, with a small
follow-up Documentation sync commit (`3546a18`).

- `Tools/dashboard/agent_launch.py`: `open_proposals_all(repo_root)` — uncapped, cross-project
  pending-proposal collector. Reuses `sessions_view.session_dirs()` directly rather than
  re-walking `dashboard_projects.known_roots()`: that function is already unsliced (every caller
  applies `[:MAX_SESSIONS]` itself), so no new directory-walk logic was needed. Each item's
  `folder` is the session's **absolute path** — `session_lifecycle.py`'s `retro_folder()` accepts
  any `os.path.isdir()` path verbatim, bypassing its single-project `reports_root()` lookup, which
  is what lets the spawned session (cwd = this checkout) mark a retro belonging to a *different*
  registered project.
- `compile_meta_retro_prompt()` / `compile_meta_retro()`: builds the one-line-per-proposal listing
  (with each proposal's `retro --mark` command already filled in) and the
  group/merge-duplicates/flag-conflicts/delegate-to-subagents/mark-on-completion/
  leave-conflicts-pending instructions, naming the
  `GitIgnoreReports/MetaReviews/<date>_MetaRetroCompile.md` output path and explicitly telling the
  spawned session not to re-invoke `/generate-meta-review`. The dedupe/conflict-flagging/subagent
  delegation/report-writing itself is carried out by that spawned, agentic session at runtime —
  the dashboard process has no agentic loop of its own, exactly as the Build section specifies —
  so those acceptance-criteria behaviours are verified by the prompt's content (tested) and by the
  design matching Backlog/0013's established spawn-a-scoped-session precedent, not by a
  deterministic unit test of the dedupe logic itself.
- Model pinned via `detect_agent()` directly (not `resolve_launch()`), mirroring
  `resume_launch.republish_feature()`'s precedent from Backlog/0013 — confirmed by a test that
  saves a `codex`/`"my-model"` `launch_config` default and checks the spawned command still uses
  `claude --model haiku`.
- `Tools/dashboard/retros_view.py`: "Compile meta retro" button added to `render_html()`'s header
  in both the empty and populated branches.
- `Tools/dashboard/dashboard_server.py`: `agent_launch.COMPILE_META_RETRO_SCRIPT` wired into
  `extra_head`; new `POST /api/compile-meta-retro` route + `_handle_compile_meta_retro` (Host/Origin
  checked, no body required, matching `_handle_implement_backlog`'s CSRF pattern given this
  action's larger blast radius).
- `Tools/governance/capabilities.json`: `dashboard.agent_launch`'s `human_judgment` extended to
  name the compile action's cross-project blast radius ("is it warranted to let a single pass
  touch every open proposal across every project right now").
- Tests: added to `Tools/dashboard/tests/test_agent_launch.py` (collector — cross-project
  aggregation, absolute-path folders, un-capped past a patched `MAX_SESSIONS`, skips
  done/retro-less sessions; spawn function — empty-state `ValueError`, model pin, prompt content),
  `test_retros_view.py` (button markup in both branches), and `test_dashboard_server.py` (new
  route — Origin rejection, successful spawn with mocked `spawn_terminal`, empty-state 400). Landed
  in these existing per-module files rather than literally `test_dashboard_views.py`: that file's
  own `RetrosViewTests` predates the later split into per-module test files, which already existed
  and are where this repo's other dashboard coverage lives — noted in the plan before
  implementation, not a late departure.
- The "51st session past the table cutoff" scenario is exercised with `sessions_view.MAX_SESSIONS`
  patched down (not 51 real fixture directories): it drives the identical un-slicing code path
  cheaply, since `open_proposals_all()` never consults `MAX_SESSIONS` at all.

**Verification:** full `Tools/dashboard` suite (106 tests) passes; `validate_capabilities.py`
shows the same 7 pre-existing, unrelated drift rows as an unmodified `main` checkout (confirmed by
diffing the two runs) — no new drift introduced. Booted the real dashboard server against a live
checkout and confirmed the button and its `compileMetaRetro()` handler render on the actual page
(client-side tab content is JSON-escaped inside the served HTML, not inlined as raw markup — the
first manual check used the wrong quoting and had to be re-run before it matched). Did not trigger
a real Terminal.app spawn during verification (macOS-only, and would have opened an unwanted
window); the spawn path itself is covered by `dry_run` tests and the existing, already-verified
`spawn_terminal`/`build_command` primitives `implement_backlog`/`republish_feature` already rely
on.
