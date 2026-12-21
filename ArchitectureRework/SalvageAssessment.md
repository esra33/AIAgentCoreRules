# Salvage assessment

**Status:** Point 2 baseline for the rework. The engineer chose an operation catalog for a la carte adoption; existing Python implementations are references, not default transfer targets. Backward compatibility is not a general requirement. The [main backlog](backlog.json) and [à la carte backlog](a-la-carte-backlog.json) hold separate priorities; transfer steps are in [TransferInstructions.md](TransferInstructions.md).

## Verdict

The rework can preserve substantial value. The strongest salvage is in engineering principles and in documented operation behaviors; implementation and interfaces are chosen per capability as it becomes needed. No complete `Rules/`, `Processes/`, or `Skills/` tree should become the new minimal bootstrap: those files mix portable guidance with C#, Unity, Claude, host-project, and historical workflow details. The architecture strategy in [Strategy.md](Strategy.md) provides the target boundaries.

## Catalog existing operations for a la carte use

| Asset | Candidate contract | Evidence and limit |
|---|---|---|
| Feature state | Authoritative `state.json`, compact reads, revision-checked atomic writes. | [Feature-state README](../Tools/feature-state/README.md) lines 3–24; [FeatureState process](../Processes/FeatureState.md) lines 32–53. Catalog these operations and read the implementation only if a selected capability needs them; migrate old state only when specifically chosen. |
| Review comment store | Thread and reply model, actor-specific statuses, fresh read under lock, atomic replacement. | [SidecarStore](../Tools/doc-review/sidecar_store.py) lines 1–6, 18–21, 72–96. Its `fcntl` lock is a portability constraint if the target includes Windows or a different language. |
| Blackboard | Append-only, per-project JSONL log and importable create/post/read/list/close operations. | [Blackboard README](../Tools/blackboard/README.md) lines 3–10, 25–42. A selected multi-agent workflow may adopt the contract, its implementation, or just selected operations. |
| Project path resolution | Configured feature/design-document roots and validation of relative paths. | [project_config.py](../Tools/setup/project_config.py) lines 1–45. Select the operations needed by adapters that access project-owned files. |
| Code graph queries | Read-only SQLite query object, per-request connection, schema check. | [graph_db.py](../Tools/code-graph/graph_db.py) lines 1–6, 37–57. Select the query operations a future code-context capability actually needs. |

These are **source locations and candidate behaviors**, not a plan to copy Python modules or maintain their interfaces. [OperationInventory.md](OperationInventory.md) records public entry points and partial-read anchors across the tools. When an operation is chosen, compare wrapping its implementation with implementing the desired behavior in the selected language. Existing tests can provide evidence about current behavior without becoming mandatory acceptance criteria.

## Preserve the decisions and principles; repackage the source

| Material | Salvageable content | Packaging change |
|---|---|---|
| Architectural principles | Human comprehensibility, justified abstractions, composition, narrow interfaces, dependency direction: [ArchitecturalPrinciples](../Rules/ArchitecturalPrinciples.md) lines 10–34, 193–205, 242–270. | Put portable principles in a core design pack. Review categorical OCP/ISP statements at lines 144–161 before making them universal; move Unity/project examples to scoped packs. |
| Coding standards | Naming, member order, access, method design: [CodingStandards](../Rules/CodingStandards.md) lines 10–47, 51–107. | Keep as a C# pack. Unity serialization and project Logger details at lines 53–67 and 164–198 need host-specific scope; they are not language-neutral bootstrap rules. |
| Resource and async rules | Acquisition/release symmetry and visible multi-step flows: [ResourceManagementRules](../Rules/ResourceManagementRules.md) lines 9–32; [MultyStepOperationsRules](../Rules/MultyStepOperationsRules.md) lines 11–15, 57–87. | Retain the principles, with language/runtime-specific examples selected only when relevant. |
| Evidence and reporting | Confirm context and signatures before implementation, ground behavior claims, lead reports with decisions and evidence: [StopAndVerify](../Rules/StopAndVerify.md) lines 29–38; [Reporting](../Rules/Reporting.md) lines 19–35. | Keep compact core obligations; select detailed tool, Unity, and report-format guidance on demand. |
| Backlog format | Stable metadata and Problem/Build/Acceptance/Resolution structure: [BacklogFormat](../Rules/BacklogFormat.md) lines 14–70. | Reuse for the rework backlog, then replace its lane references with the future route identifiers if they change. |

Preserve the workflow behaviors worth selecting, including report handoffs ([CreateFeature v3](../Processes/CreateFeature/index-v3.md), lines 5–27), parallel discovery with lead-owned reconciliation ([Phase 1](../Processes/CreateFeature/Phase1_IntakeDiscovery.md), lines 5–18), and independent audit criteria ([audit skill](../Skills/audit/SKILL.md), lines 28–41). The exact approval gates, evidence checks, and revisions need the ownership review below. The current process and skill text contains host-specific launch instructions, so copying entire files into the new runtime would preserve coupling.

## Evidence, approval, and revision ownership

These concerns do not all belong in a universal context package. A standalone capability can declare its own requirements; an integrated capability can also receive requirements from its host project and selected workflow.

| Concern | Proposed owner | Compiler's role | Source evidence |
|---|---|---|---|
| General evidence discipline | Core principle pack, with task-specific checks in workflow or capability packs. | Supply applicable source material and provenance; flag missing referenced context. It cannot decide whether a technical claim is true. | [StopAndVerify](../Rules/StopAndVerify.md), lines 29–38; [BugFix](../Processes/BugFix.md), lines 28–35 requires a diagnosis/reproduction standard. |
| Approval gate | Workflow coordinator pauses; the owning capability validates and records the actual confirmation/evidence. Host policy separately controls permission for tool execution. | Select and explain the gate rule and relevant artifacts; never record an approval or authorize a tool action. | [LargeTask](../Processes/LargeTask.md), lines 43–54; [CreateFeature v3](../Processes/CreateFeature/index-v3.md), lines 5–27; [feature-state gate](../Tools/feature-state/feature_state.py), lines 359–383; [GovernancePolicy](../Rules/GovernancePolicy.md), lines 13–29. |
| Revision/conflict handling | The capability that owns mutable state validates the expected revision under its lock and performs the atomic write. The generic pattern is reusable; each schema and transition is local. | Include the observed revision and source version in context where useful; request a fresh read after a conflict. It cannot enforce write integrity. | [feature-state mutation](../Tools/feature-state/feature_state.py), lines 335–345 and 457–461; [atomic write](../Tools/feature-state/feature_state.py), lines 232–243; [SidecarStore](../Tools/doc-review/sidecar_store.py), lines 72–96. |

This ownership split is a proposal for the new architecture, not a claim that the current files already enforce it uniformly. In particular, the feature-state service currently checks named confirmation, phase reports, transition order, and duplicate gates together ([feature-state gate](../Tools/feature-state/feature_state.py), lines 359–383). Its feature-specific conditions should be cataloged before deciding which new package owns each one.

For example, a standalone Feature Review plugin may require a reviewed document and an engineer's explicit decision before publication. An integrated Dashboard backlog item may instead inherit the host project's feature workflow, including its report and gate requirements. In both cases the compiler resolves which instructions and evidence references apply; the coordinator pauses at the gate; the owning service validates the decision and performs any revision-checked state transition. This lets context vary without making the compiler the authority for approvals or writes.

## Design inputs when selecting an operation

- Use the command catalog as an index of available operations, without carrying over CLI names or output formats by default: [command_catalog.py](../Tools/command_catalog.py), lines 2–18; [Tools README](../Tools/README.md), lines 3–13.
- Use the installer's core/host layering and conflict-preserving behavior as design references if installation becomes part of a chosen capability: [setup README](../Tools/setup/README.md), lines 35–65. Plugin registration will need host-specific adapters.
- Select Dashboard, Feature Review, Mermaid, or Code Graph behaviors according to the main microserver and later capability needs. Their current Python servers are implementation references; direct sibling imports and embedded view composition require explicit capability boundaries if selected: [dashboard_server.py](../Tools/dashboard/dashboard_server.py), lines 1–7 and 19–41; [project_server.py](../Tools/doc-review/project_server.py), lines 13–28.
- Evaluate `policy.json` and the pure governance evaluator when a host policy adapter is designed: [governance README](../Tools/governance/README.md), lines 11–17. The current enforcement hook is Claude `PreToolUse(Bash)` ([same source](../Tools/governance/README.md), lines 18–25).

## Do not transfer unchanged

- `MetaRouter.md`'s route table ([lines 132–160](../Rules/MetaRouter.md)) becomes the proposed single structured route manifest; it must not coexist as an independently edited second router.
- The terminal launcher currently builds a `codex` or `claude` command with a model and prompt ([resume_launch.py](../Tools/session-lifecycle/resume_launch.py), lines 138–174). It is a useful legacy launch path but not yet the monitorable Agent Runner Adapter in the strategy.
- Historical CreateFeature workflow versions and version-specific resume instructions ([CreateFeature v3](../Processes/CreateFeature/index-v3.md), line 5; [resume-work](../Skills/resume-work/SKILL.md), lines 54–60) are references only. Migrate a specific active workflow or run if a concrete need arises.
- The complete TDD and testing files mix general structure with Unity and project-specific conventions ([TDD template](../Processes/Templates/TDD_Template.md), lines 14–29; [TestingRules](../Rules/TestingRules.md), lines 5–38). Extract general parts and retain scoped host packs.

## Transfer boundary

For point 2, the boundary is: **catalog existing operations for selective adoption; transfer core engineering principles into scoped packs; evaluate evidence checks, approval gates, and revision rules at the package/workflow/project boundary; migrate individual data, workflows, or callers only when needed.** The main path starts with a backlog-enabled local microserver and ends with its architecture integrated. Feature Review is an à la carte standalone capability. The transfer guide names source-to-destination mappings and checks.
