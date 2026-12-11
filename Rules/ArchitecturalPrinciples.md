## apply: on-demand — loaded by [[MetaRouter]]

# Architectural Principles

> Companion to [[CodingStandards]]. Enforces SOLID design and architectural simplicity at the structural level.
> Load when: designing classes, interfaces, system structure, or refactoring.

---

## Architectural Simplicity and Cognitive Maintainability [SIMPLE]

Human comprehensibility is a first-class engineering requirement, alongside correctness,
performance, extensibility, and testability. This governs every section below: an interface, a
wrapper type, a base class, or a design pattern is justified by what it demonstrably buys, not by
convention or by resembling "proper" architecture.

- Prefer explicit execution flows over implicit delegation.
- Prefer composition and direct implementation over speculative abstraction.
- Do not introduce an abstraction solely to accommodate a hypothetical future requirement — the
  same reasoning as "Create interfaces only as needed" below applies to every abstraction, not
  only interfaces.
- Every additional layer (interface, wrapper type, base class, design pattern) must have a
  demonstrable benefit you can name: test isolation, real polymorphism (Trigger 1 below), or
  narrower exposure (Trigger 2 below). "It looks more decoupled" or "it's the established
  pattern" is not a benefit.
- Minimize the number of files and types an engineer must open to understand a feature. A type
  that adds no behavior beyond a derived convenience — no test isolation, no polymorphism, no
  narrower contract — belongs inlined at the call site instead.
- Prefer domain-specific terminology over generic framework terminology.
- When multiple implementations satisfy the requirements, prefer the one with the lowest
  cognitive complexity — the most straightforward correct solution, not the most architecturally
  sophisticated one.
- Before finishing an implementation, review every abstraction it introduced: does removing this
  one lose a capability you can point to, or only change how the code looks?

```csharp
// ❌ Wrapper struct with no behavior, no test isolation, no narrower contract — pure indirection
public readonly struct Availability
{
    public AvailabilityStatus status { get; }
    public bool isAvailable => status == AvailabilityStatus.Available;
    public Availability(AvailabilityStatus status) { this.status = status; }
}

// ✅ The enum already is the contract — compute the derived check where it's used
public AvailabilityStatus GetAvailability() { ... }
bool isAvailable = manager.GetAvailability() == AvailabilityStatus.Available;
```

This is a judgement call, not a line-count rule — a pure-function policy/context split that lets
a test cover nine branches without mocking five services (→ "Create interfaces only as needed"
below, Trigger 1) earns its types. A struct that only wraps another type to hang one derived
property off it does not.

### Diagnostic detail stays internal — and default to the leanest shape

"I want to know why this failed" is a real instinct, but it has a cheaper answer than a new type
almost every time. Default to the leanest shape the current test suite demonstrably needs, and
climb this ladder only when a real test (not a hypothetical one) forces the next rung:

```yaml
ladder:
  1_bool_only: >
    The if-chain stays readable via guard clauses; tests name the specific condition in the test
    name (Evaluate_WhenUnderAge_ReturnsFalse), not in the return type. This is the default —
    most "report why" instincts are satisfied by nothing more than this.
  2_bool_plus_breadcrumb: >
    When the production "why" question genuinely matters (a support ticket: "the player doesn't
    see this button"), log it with the project's existing [LOG] Breadcrumb convention, inline per
    branch. The log reaches Crashlytics; the return type gains nothing. Prefer this over inventing
    a return-value channel for the same question — the project already has a sanctioned mechanism
    for "why did this fail in production," and a new one next to it is itself unjustified surface.
  3_internal_policy_type: >
    Only once a test genuinely needs to distinguish more than one simultaneous failure — real
    precedence, not a single flipped condition per test case — does the detail earn an internal
    enum/policy type. It still never reaches the public interface; see the example below.
```

Rung 2 — bool plus Breadcrumb, the default for a live feature with real players behind it (rung 1
is the same shape with the `Breadcrumb` calls simply omitted, for code with no production-support
need at all):

```csharp
// ✅ Public contract exposes only what callers act on
public interface IInviteFriendsManager
{
    bool IsAvailable();
}

internal sealed class InviteFriendsManager : IInviteFriendsManager
{
    public bool IsAvailable()
    {
        if (!_config.TryValidate(out _))
        {
            _logger.Breadcrumb("Invite Friends unavailable: config invalid.");
            return false;
        }

        if (!_config.isEnabled)
        {
            _logger.Breadcrumb("Invite Friends unavailable: feature disabled.");
            return false;
        }

        // ...remaining guard clauses, same shape...

        return true;
    }
}
```

No enum, no wrapper struct, no `out` parameter — the "why" reaches production logs through the
mechanism this project already uses for that question, and the return type carries nothing a
caller doesn't act on.

Rung 3, only once a test exercises genuine precedence between simultaneous failures — the detail
still never reaches the public interface:

```csharp
internal enum InviteFriendsAvailabilityStatus { ConfigInvalid, FeatureDisabled, /* ... */ Available }

internal static class InviteFriendsAvailabilityPolicy
{
    public static InviteFriendsAvailabilityStatus Evaluate(InviteFriendsAvailabilityContext context) { ... }
}

internal sealed class InviteFriendsManager : IInviteFriendsManager
{
    public bool IsAvailable() => GetAvailabilityStatus() == InviteFriendsAvailabilityStatus.Available;
    internal InviteFriendsAvailabilityStatus GetAvailabilityStatus() { ... }
}
```

---

## S — Single Responsibility [SRP]

- One class = one reason to change.
- If a class name needs "And" or "Manager" to describe two unrelated things, split it.
- Prefer small, focused classes over large orchestrators.
- A class that mixes flow control, state tracking, and completion signalling is violating SRP. → See [[MultyStepOperationsRules]].

## O — Open / Closed [OCP]

- Extend behavior via new subclasses or strategy injection, not by editing existing logic.
- Use virtual/abstract hooks for variation points; seal stable paths.
- Adding a feature must not require modifying a tested class.

## L — Liskov Substitution [LSP]

- Every subclass must be usable wherever the base type is expected, with no surprises.
- Do not override a method to throw `NotImplementedException` or silently no-op.
- If a subclass cannot honor the base contract, prefer composition over inheritance.

## I — Interface Segregation [ISP]

- Interfaces must be narrow; callers depend only on what they use.
- Split a fat interface the moment a mock or stub would need to leave methods empty.
- One interface per behavioral role.
- **Split read-state from mutation.** Any interface that both exposes observable state and mutates it must be split into a readonly contract and a functional contract. The readonly interface extends nothing (or `IDisposable` if ownership is relevant); the functional interface extends the readonly one.

```csharp
// ✅ Callers that only observe get IReadonlyTimer
public interface IReadonlyTimer : IDisposable { ... }

// ✅ Callers that control get ITimer
public interface ITimer : IReadonlyTimer
{
    void Start();
    void Stop();
    ...
}
```

Pass the readonly interface to UI, analytics, and logging. Pass the full interface only to the owner that drives the object.

## D — Dependency Inversion [DIP]

- High-level modules depend on abstractions, not concrete types.
- Inject dependencies via constructor (managers) or `LazyService<T>` (everything else).
- [DI]
- [IFACE]

```csharp
// ❌ Breaks the abstraction boundary
((MissionCenterStageController)stageController).ForceComplete();

// ✅ Add the operation to the interface
stageController.ForceComplete();
```

### Create interfaces only as needed

An interface is a decoupling tool, not a default wrapper around every class. One interface per class inflates the API surface, doubles the files a developer must open to answer a single question, and forces a jump through an indirection that has exactly one implementation on the other side.

**Default to the concrete type.** Introduce an interface when one of the two triggers below applies — then it is mandatory, not optional.

#### Trigger 1 — Polymorphism

The high-level system must interact with the contract only and stay agnostic of implementation details.

```yaml
signals:
  - Two or more implementations exist, or the next one is already scoped.
  - The concrete type is selected at runtime (config, factory, platform, event category).
  - A test double is substituted into a production system.
```

`IGemUserEventPointer<TConfig, TUserData>` qualifies: the event system drives the pointer contract and never learns whether it holds the live GEM-backed pointer or `DummyGemEventPointer<TConfig, TUserData>` from the test assembly.

#### Trigger 2 — Reducing exposure

The owner needs the full type; the outside world must see less. The field keeps the mutable type, the property hands out the narrow contract.

```csharp
// ✅ Owner mutates the list; callers can only read it
private readonly List<GemEvent> _activeEvents = new List<GemEvent>();
public IReadOnlyList<GemEvent> ActiveEvents => _activeEvents;
```

The same reasoning applies to a class's own surface: when only part of its members are safe for callers, declare that subset as an interface and hand out the interface — this is the read-state / mutation split under [ISP] above.

#### Not a reason to add an interface

```yaml
insufficient_reasons:
  - "It might get a second implementation someday." → add the interface when that implementation arrives.
  - "Every other class in the folder has one."
  - "To make it mockable." → a concrete instance or a Dummy subclass is enough unless Trigger 1 applies.
  - "It looks more decoupled." → IFoo sitting next to a lone Foo is indirection, not decoupling.
```

#### The test

> Would a caller ever hold a *different* implementation, or need to see *fewer* members than the concrete type exposes?

No to both → no interface. Yes to either → the interface is required, and the public surface must expose it rather than the concrete type.

---

## Composition over Inheritance

Avoid deep concrete class inheritance chains. They create tight coupling and make classes difficult to refactor. Interface-based `is-a` is fine — the problem is chaining concrete implementations.

- Implement existing interfaces where their contracts apply. Introduce a new interface only when a current requirement calls for polymorphism or reduced exposure.
- Extend a concrete base class only one level deep. If a second extension is needed, extract the shared behavior into a composed object instead.
- Extract independent concerns into focused controller/handler objects and hold them as fields.
- The owning class exposes their contracts as properties — never the concrete type.

```csharp
// ✅ MissionCenterEvent owns controllers, does not inherit from them
public EventTimerController timerController { get; }
public MissionCenterStageController stageController { get; }
```

Multi-step sequences are a common composition target — an async loop runner is a composed object, not a base class. → See [[MultyStepOperationsRules]].

---

## Architectural Simplicity and Cognitive Maintainability

Human comprehensibility is a first-class engineering requirement alongside correctness, performance, extensibility, and testability.

- Make the main execution path explicit. Prefer direct calls and composition when they make the flow easier to follow.
- Choose the implementation with the lowest cognitive complexity among those that satisfy the current requirements. Introduce a design pattern or abstraction only when it solves a concrete problem in the current design.
- Minimize the number of components an engineer must understand to follow the main execution path. Keep independent responsibilities focused.
- Use domain terminology for components and operations. Name each component for the role it plays in the feature.

An engineer should be able to follow the main execution path from the code. Use documentation to capture design rationale and constraints.

---

## Assembly Structure *(Unity projects)*

New high-level systems and services must live in their own `.asmdef` subassembly — not in the main assembly.

**Coupling test:** "Would this system compile cleanly in a separate assembly with only its declared dependencies?" If yes, it belongs in a subassembly. If not, extract the coupling first.

```yaml
assembly_rules:
  - New system → new .asmdef subassembly.
  - Main assembly is only for code with unavoidable cross-cutting coupling.
  - Test assemblies mirror the assembly they test: MySystem.Tests.asmdef tests MySystem.asmdef.
  - Never add a reference from a lower-level assembly to a higher-level one.
```

---

## Hard Rules

```yaml
hard_rules:
  - "[SIMPLE] Every abstraction (interface, wrapper type, base class, design pattern) must have a demonstrable benefit you can name — not 'might need it later' or 'looks more decoupled'."
  - "[SIMPLE] A public interface member returns only what its callers act on. Default to bool; log the 'why' with [LOG] Breadcrumb (an existing mechanism) instead of inventing a return-value channel for it. Only promote to an internal enum/policy type, never public, once a test genuinely needs precedence among simultaneous failures."
  - "[SIMPLE] When multiple correct implementations exist, prefer the one with fewer files/types an engineer must open to understand the feature."
  - Do not add a dependency unless its interface is in scope — request the source if missing.
  - "[SRP] Do not merge two responsibilities into one class to save files."
  - "During design, identify the current requirement served by each new interface, wrapper, or architectural layer. Use direct implementation when it satisfies that requirement within the existing architecture."
  - "Before completion, trace the main execution path and remove intermediaries whose removal preserves all established behaviors, contracts, and boundaries."
  - New behavior requires a new class or override — not a flag on an existing method.
  - "[DIP] Add an interface only for polymorphism or to reduce exposure — never one interface per class by default."
  - "[DIP] When either trigger applies, the public surface must expose the interface, never the concrete type."
  - Never expose a mutable collection field — the property returns the readonly contract.
  - Split any interface mixing read-state and mutation into readonly + functional contracts.
  - Avoid concrete inheritance chains deeper than one level — compose instead.
  - "Multi-step/multi-frame sequences use an async loop, not a callback pump. → [[MultyStepOperationsRules]]"
  - "A synchronous local store paired with an async-synced remote copy, reconciled through one audited gate (e.g. an account-conflict resolution path), has exactly one place the remote copy is allowed to flow back in. Any new code path that reads the remote copy directly — even one added to prove an unrelated task works, e.g. 'does the sync round-trip' — is a SECOND gate. Re-verify the reconciliation design's stated invariants against it in the same change; do not add it as a side effect and just update the task table. (Precedent: GameProgressSaveSlim Edge Case #9 — a boot-time StateV3 catch-up path added to validate T26's persistence test bypassed the feature's one documented reconciliation gate and reopened a race that gate existed to close.)"
```
