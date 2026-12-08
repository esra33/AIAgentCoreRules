# 0002 — Machine-readable capabilities registry

- **Priority:** High
- **Effort:** Large
- **Lane:** large_task
- **Depends on:** none (pairs naturally with 0001)
- **Status:** Resolved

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

## Resolution

`Tools/governance/capabilities.json` now has 114 rows: all 29 current `Skills/*/SKILL.md`, every
top-level script under `Tools/*/` (one level deep per subdirectory, 78 scripts), and the 7
top-level `Processes/*.md` files, each tagged with a `kind` (deterministic / skill /
explicit-write / advisory / client-adapter / external-cli / deterministic-optional-dependency)
and the specific judgment it leaves to the engineer — modeled on
`engineering-support-kit/contracts/capabilities.json`'s format, extended with a `type` field
since this registry spans three artifact kinds.

`Tools/setup/validate_capabilities.py` walks `Skills/*/SKILL.md` and every top-level `Tools/`
script (excluding `tests/`, `__pycache__/`, `by-domain/`, `_private.py` helpers, and
`test_*.py`), diffs against the registry, and exits non-zero naming any filesystem path with no
row (and, as a cheap reverse check, any row whose file no longer exists).
`Tools/setup/test_validate_capabilities.py` covers this against a temp fixture tree — including
the acceptance criterion's scenario, a `Skills/test-dummy/SKILL.md` with no registry row — never
the live `Skills/`/`Tools/` directories. Replayed again by hand against a full copy of this repo
with a planted `Skills/test-dummy/SKILL.md`: flagged as `MISSING: Skills/test-dummy/SKILL.md has
no row in Tools/governance/capabilities.json`, exit code 1; removing it again returned to a
clean exit.

`Tools/governance/tests/test_capabilities_registry.py` runs the validator against the live repo
and is picked up by `python3 -m unittest discover -s Tools/governance/tests -p 'test_*.py'` —
item 0001's existing test entry point, since this repo has no CI pipeline to add a job to
instead. All 24 governance tests (23 from 0001 plus this one) and the 8 new validator unit tests
pass.

`Rules/MetaRouter.md`'s `[DELEGATE]` section now points at `capabilities.json` as the source of
truth for "is this Skill/Tool safe to run unattended," and `Tools/governance/README.md`'s Files
list documents the two new files.

Scope notes: "`Processes/*.md`" was read as the literal non-recursive glob (7 files), not
expanded into `CreateFeature/`'s 15 nested phase files — `CreateFeature.md`'s row notes that it's
a superseded stub deferring to `CreateFeature/index-v3.md`. "Top-level script under `Tools/`" was
defined as one level deep in each `Tools/<dir>/` plus direct children of `Tools/` itself.
