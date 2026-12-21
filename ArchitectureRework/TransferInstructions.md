# Transfer instructions for selected material

This guide describes how to move useful material into the new architecture **when its backlog item is selected**. [backlog.json](backlog.json) is the source of truth for the main architecture path; [a-la-carte-backlog.json](a-la-carte-backlog.json) is the separate source for selectable standalone features. [OperationInventory.md](OperationInventory.md) gives partial-read locations for existing operations. Existing Python modules and interfaces are references, not default transfer targets. Migrate data, callers, or workflows only for a specific need.

## 1. Establish the minimal bootstrap and pack boundaries

For **AR-02**, create a small host bootstrap containing project identity, the context-service entry point, and the host's essential safety and permission instructions. Keep host permission enforcement with the host. The bootstrap should not contain the full routing table or language-specific rules.

Transfer the following content into versioned, scoped Markdown packs. Preserve source attribution and review each rule before treating it as universal.

| Source to inspect | Destination scope | Transfer decision |
|---|---|---|
| `Rules/ArchitecturalPrinciples.md:10-34,193-205,242-270` | Core design pack | Human comprehensibility, justified abstraction, composition, narrow interfaces, dependency direction. Review categorical OCP/ISP wording before adoption. |
| `Rules/CodingStandards.md:10-47,51-107` | C# language pack | Naming, member order, access, method design. Place Unity serialization and project Logger conventions in project-specific material, not the bootstrap. |
| `Rules/ResourceManagementRules.md:9-32` and `Rules/MultyStepOperationsRules.md:11-15,57-87` | Core principle plus runtime examples | Acquisition/release symmetry and explicit multi-step flow; attach language-specific examples only where relevant. |
| `Rules/StopAndVerify.md:29-38` and `Rules/Reporting.md:19-35` | Core evidence and reporting pack | Confirm context and behavior claims; report decisions and evidence. Move detailed evidence tests to workflow/capability/project packs. |
| `Rules/BacklogFormat.md:14-70` | Backlog authoring reference | Retain Problem/Build/Acceptance structure. The rework backlog's order and scope live in JSON; tracking fields come later. |

## 2. Replace routing with one authority

For **AR-03**, translate the relevant `Rules/MetaRouter.md:132-160` route decisions into a versioned manifest. Mark every route's scope and source files. The context compiler selects an initial packet and later on-demand additions, returning source/version/provenance and the reason each source was chosen. Use shadow comparison against current loads before changing agent bootstrap behavior. Any human-readable router should be generated from the manifest, not independently edited.

## 3. Keep checks with their owners

| Concern | Transfer rule |
|---|---|
| Evidence | The compiler identifies applicable evidence instructions and source references. The workflow or capability defines concrete checks; the actor doing the work must still establish whether the evidence supports the claim. |
| Approval | The compiler explains the applicable gate. The workflow coordinator pauses. The owning capability validates and records the decision. The host separately decides tool permission. |
| Revisions | The compiler can include observed source/state versions. The service that owns mutable state checks the expected revision and performs the write. After a conflict, request a fresh read. |
| Standalone versus integrated feature | A standalone capability declares its own requirements. An integrated feature can also inherit host-project and selected-workflow requirements. Compose those requirements during context selection without making the compiler the authority for approval or writes. |

Use `Tools/feature-state/feature_state.py:335-383` and `Tools/doc-review/sidecar_store.py:72-96` as evidence for existing patterns. Do not copy the current CreateFeature gates into every capability.

## 4. Select operations one at a time

For any selected capability, read its entry points in [OperationInventory.md](OperationInventory.md), immediate dependencies, and relevant tests. Record the behavior wanted in the target capability. Check that item's `deliverables` and `implementation_language` fields before choosing file types or runtime source language. Decide whether to wrap an existing operation or implement that behavior in the selected language. Add only the required CLI, web, or MCP adapters. Define a custom migration for old data or callers only if an identified consumer needs it.

Start the main path with **AR-01**, a local microserver whose first vertical slice includes project-scoped backlog list, detail, create, edit, and reprioritize operations. Use the two JSON backlogs as its initial data contract. **AR-07** integrates the compiler, coordinator, runner, and blackboard into that same server. **AR-04 Feature Review** remains a bounded standalone option in the à la carte backlog. If selected, inspect `Tools/doc-review/sidecar_store.py:30-57`, `Tools/doc-review/review_server.py:1263-1327`, and `Tools/doc-review/project_server.py:207-283`; assess publishing and agent launch separately.

## 5. Verify each transfer

- The new pack or operation names its source and scope.
- The compiler selects mandatory material even when the agent omits it from its request.
- Selected behavior has a reviewable acceptance check in its feature brief.
- Approval and revision checks run in the owning service, not only in prompts.
- No old interface, file format, or workflow is migrated merely for backward compatibility.

Governance policy adaptation and Unity/C# tooling are recorded in [DeferredCandidates.md](DeferredCandidates.md) and are outside the selected capability backlog. This does not change host-owned permission requirements or the selected C# coding standards pack.
