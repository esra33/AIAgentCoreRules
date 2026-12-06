# 0003 — Machine-validated project/system contract

- **Priority:** High
- **Effort:** Large
- **Lane:** large_task
- **Depends on:** none

## Problem

`AIMetaData/SystemIndex.md` plus the host `CLAUDE.md` import chain are
free-text Markdown that nothing validates. A missing `SystemIndex.md` entry
for a system is a silent gap today, not a validation failure — the agent
just fails to find routing information and has to guess or ask.

`engineering-support-kit`'s `contracts/project.schema.json` (JSON Schema,
draft 2020-12) is the harder equivalent: a project contract validated by
`project.validate` before any task proceeds, with a filled example in
`templates/` to copy into a consuming project.

AIAgentCoreRules already has a partial version of this idea —
`Tools/setup/project_config.py` reads a project's `ai-agent-core.json`
(`schema_version: 1`, `paths.features`/`paths.design_documents`) — but it only
covers feature/design-doc path resolution, not the system-index routing
layer, and nothing validates the file against a schema.

## Build

- `Tools/setup/project.schema.json` — JSON Schema extending the existing
  `ai-agent-core.json` shape read by `project_config.py`, adding a
  `systems` section that can be cross-checked against
  `AIMetaData/SystemIndex.md`.
- `Tools/setup/validate_system_index.py` — scans the host project for system
  folders (however they're conventionally identified — confirm the
  convention during implementation, likely via the existing
  `Tools/code-graph/` assembly/type data) and cross-checks each one has a
  `SystemIndex.md` entry, failing loud instead of routing silently with a gap.
- Wire both into session start: call `validate_system_index.py` once per
  session from `Tools/session-lifecycle/` (the same layer that already owns
  `session_lifecycle.py`'s hooks), surfacing any gap as part of the normal
  "Session tracking" block rather than a separate manual step.

## Acceptance criteria

- `project.schema.json` validates the current `ai-agent-core.json` shape
  without changes needed to existing installed projects.
- `validate_system_index.py` run against a project with a known missing
  `SystemIndex.md` entry reports it explicitly (not silently).
- The check runs automatically at session start and its result is visible in
  the Session tracking block, without requiring a manual invocation.
