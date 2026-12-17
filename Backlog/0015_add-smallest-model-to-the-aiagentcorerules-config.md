# Add smallest model to the AIAgentCoreRules config

- **Priority:** Medium
- **Effort:** Medium
- **Lane:** small_task
- **Status:** Resolved

## Problem
Just like we have the default model, we should also add a mechanism to specify the smallest model or min model. We should also consider adding a frontier model to the config for the tasks that require it.

## Resolution

Added `smallest_model` and `frontier_model` as two new optional slots in the shared launch config
(`Tools/session-lifecycle/launch_config.py`), alongside the existing `default_model`, each
validated and normalized (including the codex `"luna"` → `None` collapse) the same way:

- `DEFAULT`/`validate()` now carry all three model fields (`MODEL_FIELDS`); `validate()` still
  requires an exact key match, so every caller passes the full schema.
- The dashboard's Config dialog (`Tools/dashboard/dashboard_server.py`'s `CONFIG_DIALOG`) gained a
  "Smallest Model" and "Frontier Model" select + custom-ID input, each mirroring the existing
  "Default Model" control.
- `Tools/dashboard/static/launch_config.js` was generalized from one hard-coded field to a
  `FIELDS` loop driving all three selects/customs identically (load, agent-change repopulation,
  save).
- Updated `Tools/dashboard/tests/test_launch_config.py` and `test_agent_launch.py` for the wider
  schema; verified end-to-end against a live dashboard server instance (GET/POST `/api/config`
  round-trips all three fields, including the `codex`/`"luna"` normalization for `smallest_model`).

Scoped deliberately to the config schema only — no resolution-path wiring (`resolve_launch`,
`LANE_AGENT_MODEL`, per-phase `recommended_model`) consumes the new fields yet. Backlog 0033
("Consider adding a hallucinations ladder") already names this item as its config-schema half and
is the place where whether/how to actually escalate between tiers gets decided; wiring these slots
into live model selection belongs there, not here, to avoid two divergent implementations.

**Follow-up:** the engineer asked for `frontier_model` to mean "use the most advanced option
available." Confirmed this should stay config-only (not session-launch wiring, which would
duplicate Backlog 0033's scope): added `MOST_ADVANCED_MODEL` to `launch_config.py` — the last
(priciest) entry of `MODEL_CHOICES` per agent (`{"claude": "opus"}`; `codex` has no listed presets
so it is omitted) — exposed via `/api/config`'s new `most_advanced_model` field. The dashboard's
"Frontier Model" select now labels its "Automatic" option "Automatic (uses opus)" for Claude
instead of a bare "Automatic", so the field's actual meaning is visible without any launch
resolution logic consuming it. Verified live: `/api/config` returns
`"most_advanced_model": {"claude": "opus"}`.

Verified: `python3 -m unittest discover -s Tools/dashboard/tests` (111 tests) and
`python3 -m unittest discover -s Tools/session-lifecycle/tests` (150 tests) both pass. No C#
changed, so `/audit`/`typecheck.py` do not apply; verification was a live run of the changed tool
(dashboard server) against real config-file data instead.
