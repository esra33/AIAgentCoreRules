# Coding Rules

The standards every piece of agent-generated code must meet. They are enforced by the process
checklists, by `cslint.py` (the mechanical tags, run by a hook on every `.cs` edit) and by
`/audit` (the judgement review).

## Non-negotiables

| Tag | Rule |
|---|---|
| EXPLICIT | No `var` — explicit types everywhere. |
| ALLMAN | Allman braces — `{` always on its own line. |
| FIELD | No public fields, ever — wrap in a property. Every injected dependency is `private readonly`. |
| ACCESS | Every member has an explicit access modifier. |
| DI | No `ServiceLocator.Instance` — use constructor injection or `LazyService<T>`. |
| IFACE | Never cast to a concrete type inside a high-level system — widen the interface instead. |
| RES | Every resource acquisition (subscription, load, timer, guard) has a matching release in the same scope. |
| ASYNC | No `async void` except event handlers and synchronous overrides bridging into async, which must have a full try/catch. |
| LOG | All logging through the project Logger wrapper — never `Debug.Log`, `Debug.LogWarning` or `Debug.LogError`. |
| LIVETEST | A `[Test]`/`[UnityTest]` method building a live `GameObject`/`MonoBehaviour`/`ScriptableObject` component or driving a coroutine directly is flagged — a coarse heuristic, since engine-driven behaviour (coroutines, `Update`, `IFuture`) can be hidden anywhere down the call chain. A synchronous-only fixture is an accepted exception; a genuine need belongs in the host's real-gameplay integration-test mechanism instead. |
| DELEGATE | Breadth goes to subagents: "where / which files / who implements" questions are delegated, and so is multi-round exploratory/trial-and-error work (browser-automation probing, iterative debug scripts) — only the final working script and its conclusion need to come back. |
| SHAPE | A tool, script or report request goes through the scope gate before any exploration. |
| TRIM | Tool output stays out of context unless the task needs it or verbosity is requested — pipe through `tail`/`grep`/`head`, use `Read` with `limit`/`offset`, summarize instead of pasting raw output. A grep for a C# type or member name has a `usages.py` / `codeindex.py` equivalent; the hook-bash suggestion is advisory only (it never blocks the command) — treat it as a hard redirect by discipline anyway and re-run the suggested command instead of reading the grep output. |

## Rule tags

Short labels used across all rule and process files. Beyond the non-negotiables above:

| Tag | Rule |
|---|---|
| BEHAV | What an engine, library, API or CLI does at runtime is a hypothesis until grounded in its source, `--help`, docs or a run. State it as a hypothesis, with how to check it. |
| CTX | Every required dependency is confirmed in context before generating; if missing, look it up, and if it cannot be found, stop and ask. |
| SIG | No signature guessing — every property, method and field is located in source before use. |
| PRES | Existing comments, XML summaries, regions and TODOs are preserved unchanged. |
| SURG | Surgical edits — only the required lines change. |
| SO | ScriptableObjects are created with `CreateInstance<T>()`, never `new T()`. |
| SYM | Subscribe and unsubscribe live in the same method pair (SetUp/TearDown, Enable/Disable). |
| SRP | One class or method, one reason to change. If the name needs "And", split it. |
| SIMPLE | Human comprehensibility is a first-class requirement alongside correctness, performance, extensibility and testability. Every abstraction (interface, wrapper type, base class, design pattern) must have a demonstrable benefit you can name — test isolation, real polymorphism, or narrower exposure — not "might need it later" or "looks more decoupled". Prefer the correct implementation with the fewest files/types an engineer must open to understand the feature. |
| GEN | Auto-generated files are never edited by hand — re-run the generator. |
| SECRET | For process discovery, output only PIDs and executable names. If project identity is needed, report only whether it matches. Keep full process arguments and environment variables out of tool output. |

## Rule files

Loaded on demand by the routing table (see [[02_WorkModes#Loading rules on demand|Work Modes and Routing]]).

| File | Covers |
|---|---|
| **Coding Standards** | Naming and semantic naming; file organization (constants → delegates → events → fields → properties → constructors → methods); accessibility (hidden fields, most restrictive setters); method design (single responsibility, readable composition, size heuristics, guard clauses, mathematical integrity, async from synchronous overrides, Try-pattern over direct get); auto-generated files. |
| **Architectural Principles** | Architectural simplicity and cognitive maintainability (every abstraction must earn its keep; default to bool + Breadcrumb logging over a new return-value shape for "why it failed"; diagnostic/precedence detail stays internal, never on the public interface), SOLID applied to our code, creating interfaces only as needed, composition over inheritance, Unity assembly structure, hard rules. |
| **Multi-Step Operations Rules** | Favour an async loop over the callback-pump pattern; bridging callback-based APIs; state tracking; guarding against mutation during execution. |
| **Resource Management Rules** | The symmetry principle; `IDisposable` scoped state instead of boolean flags; event subscriptions; Addressables. |
| **Testing Rules** | Container setup, test doubles, assertions, state reset, async tests (failure-safe release/cancel/observe of controlled operations before resource disposal; bounded, host-nonblocking cleanup; successful acquisition/disposal assertions on the success path; preserve earlier failures and report cleanup failures when no earlier failure exists), **live components in unit tests** (`[LIVETEST]`: a `[Test]`/`[UnityTest]` method building a live GameObject/MonoBehaviour or driving a coroutine should route genuinely engine-driven behaviour to the host's real-gameplay integration-test mechanism instead), naming, **idle-behavior tests for poll handlers and event listeners** (verify state unchanged across multiple ticks when data has not changed). |

## Project rules

Each host project adds its own always-loaded rules on top of these — logging wrapper setup,
release-build guards, config loading and similar. See the host project's documentation.

**Source files:** [[CoreTags]] · [[MetaRouter]] · [[CodingStandards]] · [[ArchitecturalPrinciples]] · [[MultyStepOperationsRules]] · [[ResourceManagementRules]] · [[TestingRules]]

---

← [[08_Commands|Command Reference]] · [[00_Overview|Overview]] · [[10_HostProjectLayer|Host Project Layer]] →

## Report presentation

[REPORT] in CoreTags requires Rules/Reporting.md before producing reports. Lead with outcome and action, then comparisons and expandable evidence.
Choose each view by the reader's decision. For new or materially changed report layouts, compare
alternatives at desktop and phone widths using the same records. Review the decision and evidence
tasks with readers and test collapse, filters, evidence links and cross-format facts in producers.
