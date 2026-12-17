# 0017 — Start coding-agent sessions in plan mode by default

- **Priority:** Medium
- **Effort:** Large
- **Lane:** large_task
- **Depends on:** none
- **Status:** ⚪ Partial Impl — Claude plan-mode support implemented; Codex startup support is pending a CLI version with a confirmed native option. See [Resolution](#resolution) below.

## Problem
When triggering claude or codex we should try to always start in plan mode unless specified otherwise, this should apply to any usage of buttons in both the dashboard server and the feature review server

Confirmed against the live tools: every dashboard/feature-review-server button that spawns a
coding-agent terminal funnels through one chokepoint, `build_command(agent, model, prompt)` in
`Tools/session-lifecycle/resume_launch.py:135-139`, which today returns a bare
`["claude", "--model", model, prompt]` or `["codex", prompt]` with no permission/approval flag at
all. That helper is shared by every caller across both servers:
`Tools/dashboard/agent_launch.py` (`implement_proposal:80`, `implement_backlog:112`,
`compliment_backlog:128` — the very function that fleshed out this file), `resume_launch.py`
itself (`resume_feature:195`, `resume_task:215`, `resume_batch:244`, wired into
`Tools/doc-review/project_server.py`'s `/api/resume-feature`/`/api/resume-task` routes for the
feature review server), and `Tools/doc-drift/doc_drift_view.py:93`. A separate, independent
command list exists in `Tools/new-session/new_session.py:130` (`main()`, backing the
`/new-session` command) — it builds `["claude", "--model", ..., prompt]` directly rather than
calling `resume_launch.build_command`, so it would silently diverge from whatever default this
item adds unless updated too.

Claude Code's CLI already has the primitive this needs: `claude --help` lists
`--permission-mode <mode>` with `plan` as one of the choices (confirmed by running `claude
--help` directly). Codex has no confirmed equivalent in this repo — Codex isn't installed in this
environment to check `codex --help`/`codex exec --help`, and `Backlog/0008` already tracks Codex
as a second-class adapter generally (installer flag only, no parity audit yet). All of
`build_command`'s current callers spawn a real, visible `Terminal.app` window via
`spawn_terminal`/`new_session.write_launcher` (`resume_launch.py:151-162`) — an interactive TTY
session the engineer can see and respond to, not a headless/`--print` run — so a CLI mode that
stops and waits for plan approval is compatible with how these sessions actually run.

## Status note

## Resolution

Claude Code supports `--permission-mode plan`, and Claude plan-mode support has been implemented. Codex CLI 0.177.4 has native Plan mode through interactive `/plan`, but `codex "/plan <prompt>"` sends the text as a normal prompt and does not switch modes. No confirmed startup flag or setting was found, so Codex support remains pending until a CLI version provides a reliable startup method.

## Build

- Add a `plan_mode` parameter to `build_command(agent, model, prompt)`
  (`Tools/session-lifecycle/resume_launch.py:135-139`), defaulting to `True`. When true and
  `agent == "claude"`, insert `--permission-mode plan` into the command (after `--model`, before
  the prompt, matching the existing `--model` insertion style). When true and `agent == "codex"`,
  first confirm the real Codex flag for "always present a plan/ask before acting" via `codex
  --help`/`codex exec --help` — do not guess the flag name (`[SIG]`/`[BEHAV]`); if no such mode
  exists yet in the installed Codex CLI, leave Codex's command unchanged for now and say so
  explicitly in this file's resolution rather than inventing a flag, consistent with
  `Backlog/0008` already tracking Codex parity as separate, ongoing work.
- Make the opt-out explicit, not implicit: audit every current call site of `build_command` —
  `resume_feature` (`resume_launch.py:195`), `resume_task` (`:215`), `resume_batch` (`:244`),
  `implement_proposal` (`agent_launch.py:80`), `implement_backlog` (`:112`), `compliment_backlog`
  (`:128`), and `doc_drift_view.py:93` — and decide per call site whether that action should keep
  the plan-mode default or pass `plan_mode=False`. Write the decision inline at each call site
  (one-line comment) rather than leaving future readers to infer it. As a starting judgment: a
  button that resumes an already-approved, in-flight piece of work inside a process that has its
  own plan/gate checkpoints (e.g. `resume_feature`/`resume_task`/`resume_batch`, continuing a
  feature already past its Phase 2 plan gate) is a reasonable candidate for `plan_mode=False`,
  since forcing a second, redundant plan-and-wait on top of the process's own gate adds friction
  without adding safety; a button that starts a fresh, previously-unscoped piece of work with no
  prior plan on record (e.g. `implement_backlog`, `compliment_backlog`, `implement_proposal`) is
  the case this item is actually for, and should keep the default.
- Add a global override alongside the existing per-user preferences in
  `Tools/session-lifecycle/launch_config.py` (`DEFAULT`/`validate` at `:8-30`), e.g. a
  `plan_mode` boolean next to `agent_source`/`default_model`, read by `resolve_launch` or by each
  call site before it calls `build_command`, so an engineer who wants this off everywhere can set
  it once rather than needing a code change — this is the "unless specified otherwise" the
  Problem names, at the engineer-preference level rather than only the per-action level above.
- Update `Tools/new-session/new_session.py:130` to call `resume_launch.build_command` (or
  otherwise mirror its new default) instead of constructing the claude command list inline, so
  `/new-session` doesn't silently diverge from the dashboard/feature-review-server buttons it
  already shares `write_launcher`/`terminal_script` with.
- Update `Documentation/20_Dashboard.md`'s existing `claude --model haiku` / `codex` example
  (`:72`) to reflect the new default flag, and note the per-action opt-outs decided above.
- Update `Tools/governance/capabilities.json`'s `dashboard.agent_launch` row
  (`kind: "explicit-write"`) and any sibling rows for the other callers to note in
  `human_judgment` that a spawned session now opens in plan mode by default where applicable —
  the action's `kind` doesn't change, but the safety posture of what happens right after launch
  does.

## Acceptance criteria

- `resume_launch.build_command("claude", <model>, <prompt>)` called with no `plan_mode` argument
  returns a command list containing `--permission-mode plan`; called with `plan_mode=False` it
  does not — confirmed by extending the existing `BuildCommandTests` in
  `Tools/session-lifecycle/tests/test_resume_launch.py:50-57`.
- Every current call site of `build_command` (`resume_feature`, `resume_task`, `resume_batch`,
  `implement_proposal`, `implement_backlog`, `compliment_backlog`, `doc_drift_view.py`'s caller)
  passes an explicit `plan_mode` value — none inherit a default silently — verified by reading
  each call site.
- Setting the new `plan_mode` field in `launch_config.json` to `false` suppresses
  `--permission-mode plan` from every one of those call sites without further code changes,
  confirmed with `dry_run=True` on at least one button-triggered action (e.g. `resume_feature`)
  and inspecting the returned command.
- `/new-session <prompt>` produces a command consistent with the dashboard/feature-review-server
  buttons' default (same flag present/absent under the same config), confirmed by comparing
  `new_session.py`'s built command against `resume_launch.build_command`'s for the same inputs.
- For Codex: either a confirmed real "plan/ask-first" flag is wired in the same way, or this file
  records that no such flag exists yet in the installed CLI and Codex's command is left
  unchanged — not a guessed flag name.
- `Documentation/20_Dashboard.md` and `Tools/governance/capabilities.json`'s affected rows are
  updated to match.
- `Tools/session-lifecycle/tests/test_resume_launch.py` and `Tools/dashboard/tests/test_agent_launch.py`
  still pass, plus new tests covering the plan-mode default, the per-call-site opt-outs, and the
  `launch_config.json` override.
