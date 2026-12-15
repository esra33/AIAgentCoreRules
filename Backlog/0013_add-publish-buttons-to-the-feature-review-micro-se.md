# 0013 — Add republish buttons to the feature review micro server

- **Priority:** Medium
- **Effort:** Large
- **Lane:** large_task
- **Depends on:** none
- **Status:** Resolved

## Problem

Right now we rely on manually publishing the TDD, GDD/Technical suggestion and diagrams through
the agent to Confluence. This works but is also fairly expensive from a token usage perspective
and creates unnecessary friction.

It would be a good idea to add buttons either in the Plan tab or the TDD tab to republish.

This may also require us to add a config for the feature documentation that points to the
different Confluence and Miro pages that are the target for our publishing and reading
processes.

This config could be useful long term as a JSON per feature document to track not only the
remote documentation pages but also things like the git main branch or other relevant metadata.
It would be good to have a button that lets us inspect and modify it as well.

Confirmed against the live tools: the "feature review micro server" is
`Tools/doc-review/project_server.py` + `review_server.py` (launched by
`start-preview-server`), not `Tools/dashboard` — the two are separate processes. Its real
per-feature tab list is `project_server.py:34-35` (`TITLES`/`ROLES`: Home, Plan, TDD, GDD,
Framework/Concrete Class Diagram, Flow/Sequence Diagram, LLM Performance), plus
`review_server.py`'s auto-added Progress/Doc Drift/Performance tabs (`_tabs()`,
`review_server.py:1436-1483`).

`Processes/ExternalDocPass.md` is today's entire publish mechanism, and it is **manual and
agent-driven**: every create/update call to Confluence/Miro is made by the agent's own
Atlassian/Miro MCP tools, in the main session, with hand-run size and placeholder checks
(`ExternalDocPass.md:23-38`). No scripted Confluence/Miro API client exists anywhere in this
repo — `Tools/docs-export/export_confluence.py` only reformats `Documentation/` Markdown for
manual copy-paste import, and `Tools/publish/publish.py`/`publish-work` is Git/GitHub publishing
only. Critically, `review_server.py`/`project_server.py` is a plain stdlib `http.server`
process with no MCP client and no stored Confluence/Miro credentials — **it cannot call
Confluence or Miro's API itself**. The token/round-trip cost this item wants to cut is real and
already measured: `Tools/session-lifecycle/token_breakdown.py`'s `MIRO_CONFLUENCE_BY_COMMAND`
(`:83`) puts one `serve` (page update + diagram push) at ~18.4K tokens and 3 MCP round-trips,
and the Performance tab (`review_server.py:916-939`) already surfaces this "doc review vs
Miro/Confluence" comparison per session.

A per-feature config for publish targets already exists in miniature:
`Processes/Templates/Progress_Template.md:19-21`'s `sources_of_truth` list
(`{kind, id, title, version}`, e.g. `{kind: confluence, id: "4787830785", ...}`), stored in each
feature's `state.json` and validated by `Tools/feature-state/feature_state.py`. It is populated
and bumped manually today (`ExternalDocPass.md:36`), has no Miro-board example in practice (only
Confluence), and conflates "where this was last published" with "what to republish to" — there
is no separate stable target record distinct from the last-read version.
`Backlog/0003`'s `ai-agent-core.json`/`project.schema.json` is project-level (paths, systems),
not per-feature, and is not the right home for this. The lower-friction path is extending the
existing per-feature `sources_of_truth` shape rather than inventing a new sibling JSON file.

## Build

- Decide and document the publish mechanism up front, before any UI work: since the preview
  server process has no MCP/API access of its own, a "Republish" click cannot synchronously call
  Confluence/Miro. Reuse the precedent `Tools/dashboard/agent_launch.py` already establishes for
  its own one-click actions (`implement_backlog`, `resume_feature`, `compliment_backlog`) —
  `Tools/session-lifecycle/resume_launch.py`'s `build_command`/`spawn_terminal` primitives spawn
  a scoped agent session with a specific prompt. A "Republish" button spawns an agent session
  whose only job is to run `Processes/ExternalDocPass.md`'s Publish pass for that feature's
  current local TDD/GDD/diagrams, then exit — it does not duplicate ExternalDocPass's checklist
  in new code, and it does not introduce a new credentialed Confluence/Miro REST client.
- Pin the model at spawn time rather than letting it fall through to session/config defaults:
  `resume_launch.py:29`'s `MODELS = {"claude": "haiku", "codex": None}` already makes Haiku the
  default for a Claude-spawned session, and `resolve_launch` already threads a `phase_model`
  override (e.g. `"luna"` for Codex) through `build_command`. The republish route calls
  `build_command`/`spawn_terminal` with that cheap tier fixed explicitly for this action — a
  single, self-contained session started with the right model from the outset, not a general
  session that switches models mid-task. This mirrors the named-cheap-model-per-host pattern
  `Phase1_IntakeDiscovery.md` already uses for its own delegated reviews (see `Backlog/0012`).
- Add a new POST route to `project_server.py` (alongside its existing `/api/resync-doc`,
  `/api/resync-all-docs`, `/api/resolve-drift`, `/api/resume-feature` pattern at
  `project_server.py:239-257`), e.g. `/api/republish`, taking the feature and the tab/role
  (`tdd`, `gdd`, a specific diagram) and triggering the spawn above.
- Add the button(s) to the UI: `build_page()`'s `extra_header_actions` parameter
  (`review_server.py:1364`) is defined but never passed a non-default value today — the natural
  insertion point for a feature-level "Republish" control, or add a per-tab action in the
  Plan/TDD/diagram panel markup built by `project_server.py` if republishing should be scoped to
  the tab currently open rather than the whole feature.
- Extend the `sources_of_truth` schema (`Tools/feature-state/feature_state.py`,
  `Processes/Templates/Progress_Template.md`) to separate "target to republish to" from "version
  last read," and add a real Miro-board example alongside the existing Confluence one — this is
  the config the Problem section asks for; it already lives in each feature's `state.json` and
  does not need a new parallel file. Handle the first-publish case (no existing
  `sources_of_truth` entry) explicitly rather than assuming one is always present.
- Add a row to `Tools/governance/capabilities.json` for the new route/button, `kind:
  "explicit-write"`, mirroring `external-doc-pass-process`'s existing entry — and note in that
  row (or in `Rules/GovernancePolicy.md` if it needs updating) that this action is outside
  `policy_hook.py`'s Bash-only enforcement scope (`GovernancePolicy.md:44-48`): the only
  safeguard against a bad publish is still ExternalDocPass's own size/placeholder/verify
  checklist, run inside the spawned agent session, not an automated ask/deny gate.
- If an "inspect/modify this config" button is also built (per the Problem's closing ask), scope
  it to viewing and editing a feature's `sources_of_truth` entries specifically — not a new,
  broader per-feature metadata file — consistent with the above.

## Acceptance criteria

- Clicking the new control for a feature that already has `sources_of_truth` entries spawns an
  agent session that runs `ExternalDocPass.md`'s Publish pass against that feature's current
  local TDD/GDD/diagrams, without the engineer re-typing the request, and the resulting
  `sources_of_truth` version is bumped by that session on completion.
- The preview server process itself never makes an outbound Confluence/Miro API call — publish
  actions still only happen through an agent session with Atlassian/Miro MCP access, preserving
  `external-doc-pass-process`'s existing explicit-write human-judgment gate.
- A feature with no prior `sources_of_truth` entry for a given document is handled by the same
  control (first publish), without requiring the engineer to hand-edit `state.json` first.
- The spawned republish session is launched with the cheap model tier fixed at spawn time
  (Haiku for Claude, Luna for Codex) rather than inherited from the engineer's current session
  or config default — confirm by spawning the route from a session on a different model and
  checking the launched command's model argument.
- `Tools/governance/capabilities.json` has a new row for the republish route/button with `kind:
  "explicit-write"`.
- `Tools/doc-review`'s and `Tools/feature-state`'s existing test suites still pass, plus new
  tests covering the new POST route and the extended `sources_of_truth` schema handling.

## Resolution

Built as a feature-level "Republish" control (not per-tab; the standalone
inspect/modify-`sources_of_truth` editor was scoped out as a follow-up, per the plan's "Scope
decision") spawning a model-pinned agent session, plus a follow-on `ai-agent-core.json`
`publishable` gate added after the engineer tested the first increment. Full plan and discovery
notes: `GitIgnoreReports/Sessions/2026-12-14_1106_large-task_cc469121/plan.md`.

**Increment 1 — Republish button** (`agent/0013-republish-button`, merged `c00016f`):
- `Tools/session-lifecycle/resume_launch.py`: `republish_feature(repo_root, feature_name,
  dry_run=False)`, using `detect_agent` directly (not `resolve_launch`) so the cheap model tier
  (Haiku for Claude, no `--model` flag / Luna for Codex) is fixed regardless of the engineer's
  saved `launch_config` default or current session model; `republishFeature(button)` JS mirroring
  `resumeFeature`.
- `Tools/doc-review/project_server.py`: `/api/republish` POST route, `_handle_republish`, and a
  Republish button rendered via `build_page()`'s previously-unused `extra_header_actions` when a
  migrated feature is selected.
- `Tools/feature-state/feature_state.py`: additive-only `sources_of_truth` schema change — a new
  optional `role` field (string if present), naming which local TDD/GDD/diagram artifact an entry
  is the publish target for. Real production `sources_of_truth` data (`TripleMatch3D`) is far more
  heterogeneous than the template's `{kind, id, title, version}` shape, so no stricter per-entry
  validation was added — which entries to republish to remains the spawned agent's own judgment
  call, reading `sources_of_truth` + the local docs, same as a human follows `ExternalDocPass.md`
  today.
- Docs/governance: `Processes/Templates/Progress_Template.md` and `Documentation/13_FeatureState.md`
  updated for the `role` field and a Miro example; `Tools/governance/capabilities.json` gained
  `doc-review.republish` (`kind: explicit-write`), noting the route sits outside
  `policy_hook.py`'s Bash-only scope.

**Increment 2 — `publishable` project config gate** (engineer-requested follow-on after testing
increment 1): `ai-agent-core.json` gained an optional `publishable: boolean` (default `true`).
`Tools/setup/install.py` asks at install time ("Enable publishing for this project? [Y/n]", or
`--publishable yes/no` non-interactively); `project_server.py`'s button and `/api/republish`
route both also require `project_config.is_publishable(project)` (defense in depth). First pass
(`agent/0013-publishable-config`, merged `8c72d4f`) only asked on a brand-new install; testing
against `TripleMatch3D`'s real, pre-existing `ai-agent-core.json` (which predates this field)
showed re-running `install` never prompted, since an existing config's default-filled value read
as "already defined." Fixed (`agent/0013-publishable-upgrade-prompt`, merged `74b2cb1`):
`prepare_install` now checks the raw on-disk JSON for a literal `publishable` key — present means
locked (as before); absent means ask/honor-the-flag/default-silently, then `write_install` patches
just that key into the existing file via a new branch rather than only ever creating one.

**Verification:** full `Tools/doc-review`, `Tools/session-lifecycle`, `Tools/feature-state`, and
`Tools/setup` (`test_project_config.py` et al.) suites run after each increment, plus
`Tools/setup/validate_capabilities.py`, plus a real end-to-end install smoke test against a
scratch config shaped like `TripleMatch3D`'s. A small number of pre-existing, unrelated
failures were found and left alone (confirmed identical on the unmodified `main` checkout before
any edits): two `Tools/doc-review/tests/test_page_contract.py` failures; two
`Tools/session-lifecycle/tests/test_resume_launch.py::ResumeFeatureTests` failures from this
machine's real `~/.dashboard_config/config.json` leaking into a test class that doesn't isolate
`launch_config.config_path()`; four `Tools/feature-state/tests/test_migrate_workflow_v3.py`
errors from `zip(..., strict=True)` requiring Python 3.10+ while this environment runs 3.9.6;
`Tools/setup/test_project_config.py::test_worktree_config_is_local_when_cli_discovers_project`
failing because this machine's `~/.gitignore_global` has a blanket `*ai-agent-core.json` rule
that blocks that test's own throwaway fixture repo's `git add`; and 7 pre-existing
`capabilities.json` drift rows unrelated to the new `doc-review.republish` entry.
