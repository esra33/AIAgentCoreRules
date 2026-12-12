# 0013 — Add republish buttons to the feature review micro server

- **Priority:** Medium
- **Effort:** Large
- **Lane:** large_task
- **Depends on:** none
- **Status:** Open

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
