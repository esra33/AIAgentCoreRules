# 0010 — Governance for "no GameObject/running-game unit tests"

- **Priority:** Medium
- **Effort:** Medium
- **Lane:** large_task
- **Depends on:** none (pairs naturally with 0002's capabilities registry and the existing `cslint.py` tag-lint hook)

## Problem

During `GameProgressSaveSlim` Phase 3 (TripleMatch3D, 2026-12-05), the engineer referenced
"an actual rule" against writing unit tests that instantiate `GameObject`s or run coroutines
without actually starting the game — assuming it already existed. A check against
`AIAgentCoreRules/Rules/TestingRules.md`, `ArchitecturalPrinciples.md`, `CodingStandards.md`,
and the host project's `TripleMatchAiMetaData/Rules/TestingSetup.md` found **no such rule
written verbatim anywhere**. The only sanctioned alternative is implicit: the UseCaseScenario
system (`TripleMatchAiMetaData/Systems/DebugTooling.md`'s "Use-case scenario runner" section),
documented as the Edit Mode → real-gameplay integration-test mechanism, with no explicit
cross-reference from `TestingRules.md` steering an agent toward it instead of a GameObject-based
NUnit test.

The concrete trigger case: `LivesUnitTests.SilentLivesPrize_WithoutVisuals_DoesNotTouchTheHudLockCount`
instantiated a real `GameObject` + `LivesUI` component and called `prize.Process()` (which
drives a coroutine) from inside a plain `[Test]` method — exactly the shape this rule should
forbid, and exactly the shape a mechanical lint check could catch before it's written.

## Build

- A new rule block in `Rules/TestingRules.md` (or a project-specific equivalent like
  `TestingSetup.md`, if the "use UseCaseScenario instead" redirect is project-specific rather
  than universal): explicitly forbid instantiating `GameObject`/`MonoBehaviour`/`ScriptableObject`-backed
  live components or driving coroutines inside an EditMode/PlayMode `[Test]` method meant to be
  a unit test, and name the sanctioned alternative (the project's UseCaseScenario pattern, or
  whatever equivalent integration-test mechanism exists for a project without one).
- A mechanical check in `Tools/unity-tools/cslint.py` (or a sibling script) that flags, on
  changed test files, patterns like `new GameObject(`, `.AddComponent<`, `StartCoroutine(`, or a
  `MonoBehaviour` field constructed directly inside a method tagged `[Test]`/`[UnityTest]` —
  report-only at first (matching this repo's non-destructive stance), wired into the existing
  `hook-lint` session hook alongside the current mechanical tags.
- Cross-reference from `Rules/MetaRouter.md`'s `write_or_modify_tests` routing entry and/or
  `TestingRules.md`'s header so an agent classifying "writing or modifying any test code" loads
  this rule in the same pass as the rest of `TestingRules.md`, not as a separate lookup.

## Acceptance criteria

- `TestingRules.md` (or the appropriate project rule file) states the prohibition and names the
  integration-test alternative in one place an agent would actually read before writing a test.
- `cslint.py` flags a reintroduction of the `SilentLivesPrize_WithoutVisuals_...`-shaped test
  (GameObject + coroutine inside `[Test]`) on a changed test file.
- No existing passing test is flagged as a false positive — verified by running `cslint.py`
  against the current test suite before wiring it into `hook-lint`.
