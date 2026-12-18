# Fix install for AIAgentCoreRules

- **Priority:** Medium
- **Effort:** Medium
- **Lane:** small_task
- **Depends on:** none
- **Status:** Resolved

## Problem
The install for the agent core rules project right now has problematic pickers for choosing the output paths that are residues from the process being executed against unity and using GitIgnore as a baseline.

Instead, we should offer the following options per output directory target for the picker:

1. ProjectRoot
2. ProjectRoot/GitIgnoreAIOutput
3. User entered path.

## Acceptance criteria

- A first-time interactive host install offers all three choices independently for features,
  design documents, and the doc-drift registry.
- Each preset resolves to the named directory, and a typed project-relative path can point
  to a directory that will be created later.
- The installer persists each selection in `ai-agent-core.json` and preserves it on reinstall.
- Existing projects can preview and apply an explicit migration from the legacy directories.
  Migration records all three paths in `ai-agent-core.json` and preserves the other settings.
- The default installer populates and refreshes Codex skills alongside Claude skills on first
  install and reinstall. The explicit `--agent` flag supports single-agent setup.

## Resolution

Replaced the native folder dialogs with a terminal menu for each output target. ProjectRoot
is stored as `.`. Pressing Enter chooses `GitIgnoreAIOutput`, and the custom option accepts a
project-relative folder. Noninteractive installs and `--defaults` retain the legacy defaults
for targets without explicit CLI overrides.

Ran all 82 setup tests and 16 doc-drift tests. Exercised `install.sh` through a pseudo-terminal
against three temporary Git projects containing copies of real repository documentation.
Verified all nine target and choice combinations through the saved config and the resolver
CLI. Also checked that preview leaves the project unconfigured, an escaping path fails before
configuration is saved, and reinstall preserves the saved configuration byte for byte.

Added `Tools/setup/migrate_output_paths.py` for older projects. It previews the proposed paths
and relocations, moves legacy output on `--apply`, and records `paths.features`,
`paths.design_documents`, and `paths.doc_drift` after the moves succeed. For custom or shared
sources, `--config-only` saves the destinations after a separate relocation.

The expanded setup suite passed all 87 tests and the doc-drift suite passed all 16. A
temporary host project with copied feature state, feature documents, and a doc-drift registry
verified preview, migration, byte-for-byte file integrity, path resolution, and reinstall.

The standard `install` and `check` commands now default to both agents. The Codex installer
links core and host skills into `.agents/skills/`, adds missing links on reinstall, and prunes
dangling links to managed skills. It creates `AGENTS.md` if needed.

All 88 setup tests and 16 doc-drift tests passed. A default self-install in a temporary
checkout linked all 32 repository skills for both agents. Preview reported a renamed skill
before reinstall pruned its old link and installed the new one. The host upgrade test also
verified that existing `AGENTS.md` and local Codex skills were preserved.
