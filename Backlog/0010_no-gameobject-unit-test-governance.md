# 0010 — Governance for "no GameObject/running-game unit tests"

- **Priority:** Medium
- **Effort:** Medium
- **Lane:** large_task
- **Depends on:** none (pairs naturally with 0002's capabilities registry and the existing `cslint.py` tag-lint hook)
- **Status:** Resolved (2026-12-14)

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

## Resolution (2026-12-14)

**Rule.** `Rules/TestingRules.md` gained a "Live Components in Unit Tests" section ([[CoreTags]]'s
new `[LIVETEST]` tag): a `[Test]`/`[UnityTest]` method that builds a live
`GameObject`/`MonoBehaviour`/`ScriptableObject` and exercises engine-driven behaviour through it
(a coroutine, an `Update`-loop continuation, an `IFuture`-style async chain) needs the game
actually running to behave correctly — inside a plain test it silently doesn't, and the test can
pass while testing nothing. `TripleMatchAiMetaData/Rules/TestingSetup.md` (+ its
`Documentation/05_TestSetup.md` page) names the project's concrete alternative: the **Use-case
scenario runner** (`DebugTooling.md`), Edit Mode → real gameplay → PASS/FAIL via
`IUseCaseScenarioSource`. The prohibition lives inside `TestingRules.md` itself (not a separate
file), so `MetaRouter.md`'s existing `write_or_modify_tests` routing entry already loads it in the
same pass — no separate router cross-reference was needed.

**Mechanical check.** `cslint.py` (+`_csparse.py`'s existing member/attribute parsing) gained
`[LIVETEST]`: it flags `new GameObject(`, `.AddComponent<`, or `StartCoroutine(` appearing inside
the body of a method whose own attribute is `[Test]`/`[UnityTest]` — a helper/harness method or a
`[SetUp]`/`[TearDown]` method merely called by a test is out of scope. Unit tests added to
`tests/test_cslint.py` (`LiveTestChecksTests`) cover the flagged shape (reproducing
`SilentLivesPrize_WithoutVisuals_...`'s GameObject+AddComponent-in-`[Test]` pattern, plus a
`StartCoroutine(` case in `[UnityTest]`) and the quiet cases (`[SetUp]`, a private helper, and a
test that calls a helper instead of constructing the GameObject itself). Full suite:
`python3 -m unittest discover -s tests` → 44/44 passing.

**False-positive finding, and the scope decision it forced.** Running `cslint.py --all-lines`
against TripleMatch3D's full `Assets/Scripts/UnitTests/` tree (209 files) surfaced 78 flagged
lines across 22 existing `[Test]`/`[UnityTest]` methods in 13 files (e.g. `ScreenInputTests.cs`,
`PrizeSystemUnitTests.cs`, `CSGiftingStateOrchestrationTests.cs`) — all `new GameObject(`/
`.AddComponent<` fixture construction, zero `StartCoroutine(` anywhere in the test tree. A
narrower check (flag only `StartCoroutine(` literally present in the test method, or require it
co-occurring with the GameObject construction) would have been false-positive-free against the
existing suite, but the engineer's call (session discussion, 2026-12-14) was to keep the broad
check: the actual engine-driven call (e.g. an `IFuture`-style continuation) can be hidden
arbitrarily deep in the call chain, so `StartCoroutine(` text presence is not a reliable signal
either way, and a `[Test]` building a live component purely for a synchronous fixture is already
normal, accepted practice here. `[LIVETEST]` is therefore deliberately coarse and report-only —
same human-judgment posture as every other cslint tag (`Tools/governance/capabilities.json`'s
existing `human_judgment` note already covers "accepted exception" cases generically, so it did
not need editing). The acceptance criterion holds in cslint's normal operating mode: a clean
working tree has nothing to lint (changed-lines only), and `--all-lines` was the deliberate
pre-flight check that surfaced this finding before wiring anything in — not a validation that
needed to come back silent. The 22 existing methods are accepted exceptions, not bugs to fix now.

**Wiring.** No separate wiring step was needed: `hook-lint` (`session_lifecycle.py cmd_hook_lint`)
already calls `cslint.lint_file()` on every edited `.cs` file, so `[LIVETEST]` is live the same way
every other tag became live when it was added.

**Files:** AIAgentCoreRules `Rules/TestingRules.md`, `Rules/CoreTags.md`,
`Tools/unity-tools/cslint.py`, `Tools/unity-tools/tests/test_cslint.py`,
`Documentation/09_CodingRules.md`, `Documentation/16_UnityTools.md`; TripleMatchAiMetaData
`Rules/TestingSetup.md`, `Documentation/05_TestSetup.md`.
