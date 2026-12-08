# 0003 — Machine-validated project/system contract

- **Priority:** High
- **Effort:** Large
- **Lane:** large_task
- **Depends on:** none
- **Status:** Resolved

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

## Resolution

`Tools/setup/project.schema.json` is a real JSON Schema (draft 2020-12) for `ai-agent-core.json`:
`schema_version` (const 1) and `paths` (required `features`/`design_documents`) as before, plus a
new, entirely optional `systems` section (`enabled`, `index`, `systems_dir`, `exclude`) — absent
by default, so every current 2-key installed config validates unchanged.
`Tools/setup/project_config.py` itself needed no changes.

`Tools/setup/validate_system_index.py` is the machine validator: a small (~30-line) interpreter
for just the JSON-Schema keywords the contract uses (`type`/`const`/`required`/`properties`/
`additionalProperties`/`items`/`minLength`) checks `ai-agent-core.json` against the schema file
directly, so the two can't drift apart — no new pip dependency (confirmed neither this repo nor
`engineering-support-kit`'s own `contracts/project.schema.json`, the named prior art, import
`jsonschema`; ESK's copy has no enforcing code at all). A "system" is one `.asmdef` subassembly —
`Rules/ArchitecturalPrinciples.md`'s own explicit system-boundary convention — discovered with a
pruning `os.walk` (not `Tools/code-graph`'s SQLite index, which needs a prior build and isn't
guaranteed fresh at session start); `.Tests`/`.Editor`/`.EditorTests` companion assemblies fold
into their parent system's name. `SystemIndex.md` is located at the same host-layer precedence
`Tools/setup/install.py` already establishes. A system "has an entry" when `SystemIndex.md`'s
text contains a `Systems/<Name>` path reference or a `[[Name]]` wikilink.

Verified against real data, not just synthetic fixtures: scanning `/Users/aramirez/Documents/
Projects/TripleMatch3D`'s actual tree surfaced that `Assets/Plugins/` — Unity's own convention for
vendored/third-party code — holds dozens of third-party SDK `.asmdef`s (JamCity's internal SDKs,
Disney RainbowCore, Febucci, Google Play Games, Helpshift, etc.); `Plugins` was added to the
built-in exclusion defaults (alongside `Library`, `Temp`, `obj`, `bin`, `Logs`, `UserSettings`,
`node_modules`, `PackageCache`, and both externals-layer directory names) as a direct result.
With that fix, a scoped real-data run (via the new `systems.systems_dir` override, against the
genuinely empty `AIMetaData/SystemIndex.md` this workspace already has) found exactly 31 real,
project-owned systems and reported all 31 as gaps — correct, since that file has no entries yet.

Session-start wiring mirrors the existing `feature_hint` precedent exactly:
`Tools/session-lifecycle/session_lifecycle.py` imports `validate_system_index` (`Tools/setup` was
already on its `sys.path`) and a new `system_index_hint(project_dir)` is spliced into
`cmd_hook_start`'s printed lines. It is silent when there is nothing to report (no host layer, no
systems, or everything cross-checked) and names every schema violation and missing entry when
there is.

Tests: `Tools/setup/test_validate_system_index.py` (16 tests — schema shape acceptance/rejection
per criterion #1, discovery/cross-check/exclusion/override behaviour, a CLI subprocess
end-to-end run for criterion #2) and `Tools/session-lifecycle/tests/test_system_index_hint.py`
(4 tests, including `cmd_hook_start`'s captured output for criterion #3). `Tools/governance/
capabilities.json` gained a row for the new script. All of `Tools/setup`, `Tools/session-lifecycle`,
and `Tools/governance`'s suites pass except two pre-existing failures confirmed unrelated to this
change (and present on the pre-change tree too): a `git add` global-gitignore interaction in
`test_project_config.py`'s worktree test, and a `sonnet`/`haiku` model-default mismatch in
`test_resume_launch.py`. Documented in `Documentation/01_Setup.md`, `Documentation/
10_HostProjectLayer.md`, and `Tools/setup/README.md`.
