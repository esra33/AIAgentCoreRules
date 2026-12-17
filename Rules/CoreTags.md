## apply: always

# Core Rule Tags

Short labels defined here once and referenced across all rule and process files.
Any file that uses a tag inherits the full definition below — no re-statement needed.

---

## Tag Definitions

| Tag | Rule |
|---|---|
| **[REPORT]** | Read and apply [[Reporting]] (Rules/Reporting.md) when the user or workflow calls for a formal report or when designing automated reports. Keep ordinary replies conversational. |
| **[CTX]** | All required dependencies must be confirmed in context before generating. If anything is missing: look it up; if it cannot be found, STOP — do not generate, request the file. Note: This rule currently has no mechanical enforcement (unlike grep → codeindex, which has a hook). A PreToolUse hook extending `cmd_hook_bash`'s regex to include multiple `codeindex.py` calls on the same type would prevent this gap from being repeatedly discovered per session. |
| **[SIG]** | No signature guessing. Every property, method, and field must be physically located in provided source text before use. |
| **[BEHAV]** | What an engine, library, API or CLI does at runtime is a hypothesis until grounded in its source, `--help`, docs or a run. State it as a hypothesis, with how to check it. |
| **[PRES]** | Preserve all existing comments, XML summaries, regions, and TODOs unchanged. |
| **[SURG]** | Surgical edits only — change only the required lines; surrounding code must be character-perfect. |
| **[SO]** | Unity ScriptableObjects: `CreateInstance<T>()` only, never `new T()`. |
| **[RES]** | Every resource acquisition (subscription, load, timer, guard) requires a matching release in the same logical scope. |
| **[SYM]** | Subscribe and unsubscribe must be in the same method pair — `SetUp/TearDown`, `Enable/Disable`, `SetupEvent/CleanupEvent`. |
| **[DI]** | No `ServiceLocator.Instance` — use constructor injection or `LazyService<T>`. |
| **[IFACE]** | Never cast to a concrete type inside a high-level system — widen the interface instead. |
| **[ASYNC]** | No `async void` except event handlers and synchronous overrides bridging into async. Bridging overrides must have a full `try/catch`. |
| **[SRP]** | One class or method = one reason to change. If the name needs "And", split it. |
| **[SIMPLE]** | Human comprehensibility is a first-class requirement alongside correctness, performance, extensibility, and testability. Every abstraction (interface, wrapper type, base class, design pattern) must have a demonstrable benefit you can name — test isolation, real polymorphism, or narrower exposure — not "might need it later" or "looks more decoupled". Prefer the correct implementation with the fewest files/types an engineer must open to understand the feature. |
| **[GEN]** | Auto-generated files must not be edited manually — re-run the generator tool instead. |
| **[EXPLICIT]** | No `var` — all types must be declared explicitly everywhere. |
| **[ALLMAN]** | Allman braces — `{` always on its own new line. |
| **[ACCESS]** | All access modifiers must be explicit on every member — no implicit defaults. |
| **[FIELD]** | No public fields — wrap in a property. Every injected dependency is `private readonly`. |
| **[LOG]** | All logging via the project Logger wrapper only. Never `UnityEngine.Debug.Log`, `Debug.LogWarning`, or `Debug.LogError`. In a `catch`: `_logger.Breadcrumb(...)` for a non-fatal context note (not surfaced in Crashlytics — e.g. "treat as absent" per an Edge Case decision); `_logger.Error("<custom message>")` followed by `_logger.Exception(e)` for a genuine failure that should be tracked in Crashlytics (real call-site shape: `Assets/Scripts/UI/MissionCenter/MissionCenterMissionView.cs:144-147`). |
| **[SECRET]** | Never print, echo, log or slice any part of a credential value. Check a credential's shape with booleans only; if a fragment leaks, say so and recommend rotating it. |
| **[TRIM]** | Tool output (bash stdout, file dumps, logs) stays out of context unless the task needs it or the engineer asks for verbosity — pipe through `tail`/`grep`/`head`, use `Read` with `limit`/`offset`, summarize instead of pasting raw output. Every call that re-reads a bloated result pays for it again. Example: confirming a single field/property's value or default (e.g., a constant like `DEFAULT_ACTIVE_STATUS`) is a `codeindex.py show <Type>.<Member>` call, not a whole-file `Read`. A `grep` for a C# type or member name always has an indexed equivalent (`grep -rn "SuperLightBall" Assets/Scripts` → `usages.py SuperLightBallManager`; "where is X declared" → `codeindex.py where X`). Plain `grep` for a known C# type or member name (e.g., over `Assets/Scripts/**/*.cs`) is an UNCONDITIONAL redirect to `usages.py`/`codeindex.py`, not a suggestion: stop, re-run the indexed command, and do not read on from the grep output. The hook-bash hook's suggestion is advisory only (it injects a note but never blocks the command), but treat this redirect as a hard requirement by discipline. When an exact `codeindex.py`/`usages.py`/`grep` query for a *concept* (not a known symbol name — "what handles checkpoint-resume logic") comes up empty, fall back to `Tools/semantic-search/lookup.sh "<natural-language query>"`: a local, Ollama-backed meaning match over code and `Documentation/`/`Rules/`/`Processes/` content, ranked by cosine similarity, no cloud dependency. Requires a local Ollama with the embedding model installed (the project installer offers to set this up); when it is not available, say so and skip the fallback rather than block on it. Details: [[22_SemanticSearch]]. |
| **[DELEGATE]** | Breadth goes to subagents: any "where / which files / who implements" survey runs in an Explore agent (one per area, in ONE message), not inline. When and when not to: [[MetaRouter]]'s [DELEGATE] section. |
| **[SHAPE]** | A tool/script/report request hits the [[StopAndVerify]] Scope Gate (one-off vs reusable; Editor/runtime/CLI) before any exploration. |
| **[GOV]** | `Tools/governance/policy.json`'s deny/ask rules are real, not advisory: deny blocks, ask prompts, a hook crash/timeout denies. Never route around a block or pre-empt an ask prompt. Full semantics: [[GovernancePolicy]]. |
| **[LIVETEST]** | A `[Test]`/`[UnityTest]` method building a live `GameObject`/`MonoBehaviour`/`ScriptableObject` component (`new GameObject(`, `.AddComponent<`) or driving a coroutine (`StartCoroutine(`) directly in its body is mechanically flagged — a coarse heuristic, since engine-driven behaviour (coroutines, Update loop, IFuture) can be hidden anywhere down the call chain. A synchronous-only fixture is an accepted exception; a genuine need for engine-driven behaviour belongs in the host project's real-gameplay integration-test mechanism instead. Full rule: [[TestingRules]]. |

---

### Hook Timing Note

Sessions started via hook can have `tracking_started_at` postdate real work already done in the turn. This means metrics.md router trace only covers the tail—not a bug, but worth calling out so future retros don't wrongly interpret an empty/sparse early trace as "nothing was loaded."
