# 0002 — Machine-readable capabilities registry

- **Priority:** High
- **Effort:** Large
- **Lane:** large_task
- **Depends on:** none (pairs naturally with 0001)

## Problem

`engineering-support-kit`'s `contracts/capabilities.json` is a registry of
~30 capabilities, each tagged `deterministic` / `skill` / `explicit-write` /
`advisory` / `client-adapter` / `external-cli` /
`deterministic-optional-dependency`, paired with the specific human judgment
it does **not** automate. AIAgentCoreRules has no equivalent single source of
truth — the closest thing is scattered implicitly across individual
`Rules/`/`Skills/` files, which makes it harder to answer "is this Skill safe
to run unattended?" without reading its full `SKILL.md`. This same ambiguity
is exactly what `Rules/MetaRouter.md`'s mode classification depends on
getting right, so a wrong read compounds.

## Build

- `Tools/governance/capabilities.json` — one entry per Skill (all 26 under
  `Skills/`), Tool script (the scripts under `Tools/unity-tools/`,
  `Tools/code-graph/`, `Tools/session-support/`, `Tools/publish/`, etc.), and
  Process (`Processes/*.md`), each tagged with its kind and the judgment call
  it explicitly leaves to the human (e.g. `publish-work`:
  `explicit-write` + "which branch/PR to target and when to actually push").
- `Tools/setup/validate_capabilities.py` — a validator that walks
  `Skills/*/SKILL.md` and `Tools/*` and flags anything missing a
  `capabilities.json` row, so new Skills/Tools can't silently drift out of
  the registry the way `Documentation/` already has (see item 0004).
- Wire the validator into the same place item 0001's audit tooling lands
  (`Tools/governance/`), or into an existing CI-ish entry point if one is
  identified during implementation.

## Acceptance criteria

- `Tools/governance/capabilities.json` has a row for every current
  `Skills/*/SKILL.md` and every top-level script under `Tools/`.
- `validate_capabilities.py` exits non-zero and names the missing item when a
  new Skill or Tool is added without a registry row — verify by temporarily
  adding a dummy `Skills/test-dummy/SKILL.md` and confirming it's flagged.
- The registry is referenced from at least one place where "is this safe to
  automate" matters today (e.g. `Rules/MetaRouter.md`'s `[DELEGATE]` section
  or `Rules/StopAndVerify.md`'s Scope Gate).
