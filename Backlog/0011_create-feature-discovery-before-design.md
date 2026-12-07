# 0011 — Run CreateFeature discovery before technical design

- **Priority:** Medium
- **Effort:** Medium
- **Lane:** large_task
- **Status:** Resolved

## Problem

CreateFeature currently asks the engineer to approve the TDD, task list, and use cases at the end of Phase 1, before Phase 2 discovery. This can force an early decision about components, contracts, or diagrams that depends on evidence collected in Phase 2. In StoryEngine DSE-16, deciding whether the inspector needs distinct story loaders or a class diagram depends on examining representative local Google Drive and Git story projects.

## Proposed workflow

- **Phase 1 — GDD intake and discovery.** Confirm the GDD, then inspect relevant systems, representative inputs, and constraints. Record any open questions. Gate 1 approves the scope and discovery findings.
- **Phase 2 — Design and planning.** Use the discovery findings to develop the TDD, choose diagrams that explain the actual design, and prepare the task list, use cases, and optional-section decisions. Gate 2 approves the design and implementation plan before coding.

## Acceptance criteria

- CreateFeature instructions, gate validation, phase handoffs, resume commands, and preview labels agree on the responsibilities and required artifacts for each phase.
- A new feature can pass Gate 1 with a confirmed GDD and approved discovery findings. Gate 2 requires the approved TDD, task list, use cases, and applicable section decisions before implementation.
- Existing in-progress features retain their approvals and can resume under their recorded workflow or use an explicit migration.

## Resolution

New features use CreateFeature workflow v3. Phase 1 confirms the GDD and approves a registered discovery report. Phase 2 uses the findings to develop and approve the TDD, task list, use cases, design report, and TDD section decisions before implementation. The state tool validates the required evidence. Creation, resume, phase handoffs, session labels, and preview tabs use the same phase definitions.

Existing features keep their recorded v1 or v2 workflow and approvals. The `migrate-feature-workflow` skill offers explicit v2-to-v3 migration with a dry run, fingerprint check, and backup. V2 intake and design resume at v3 discovery with prior approvals preserved as history. V2 implementation and verification keep their current phase and approvals.

## Verification

- Created a v3 feature through the CLI. Gate 1 accepted a confirmed GDD and discovery report. Gate 2 refused progression until the planning documents and section decisions were registered, then advanced to implementation. The preview showed the expected gates, phase titles, and report tabs.
- Verified v1 and v2 resume on disposable copies of AgentSDK and DSE-16. Ran the migration skill's CLI flow on the DSE-16 copy and checked its backup, resulting phase, and preview. Unit tests covered migration from all four v2 phases and interrupted apply recovery.
- Feature-state passed 39 tests and session lifecycle passed 137 tests. Doc review passed 193 of 195 tests. Both failures reproduced on the base checkout in the existing page-contract tests.
