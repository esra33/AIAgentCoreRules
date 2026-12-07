# 0011 — Run CreateFeature discovery before technical design

- **Priority:** Medium
- **Effort:** Medium
- **Lane:** large_task
- **Status:** Backlog

## Problem

CreateFeature currently asks the engineer to approve the TDD, task list, and use cases at the end of Phase 1, before Phase 2 discovery. This can force an early decision about components, contracts, or diagrams that depends on evidence collected in Phase 2. In StoryEngine DSE-16, deciding whether the inspector needs distinct story loaders or a class diagram depends on examining representative local Google Drive and Git story projects.

## Proposed workflow

- **Phase 1 — GDD intake and discovery.** Confirm the GDD, then inspect relevant systems, representative inputs, and constraints. Record any open questions. Gate 1 approves the scope and discovery findings.
- **Phase 2 — Design and planning.** Use the discovery findings to develop the TDD, choose diagrams that explain the actual design, and prepare the task list, use cases, and optional-section decisions. Gate 2 approves the design and implementation plan before coding.

## Acceptance criteria

- CreateFeature instructions, gate validation, phase handoffs, resume commands, and preview labels agree on the responsibilities and required artifacts for each phase.
- A new feature can pass Gate 1 with a confirmed GDD and approved discovery findings. Gate 2 requires the approved TDD, task list, use cases, and applicable section decisions before implementation.
- Existing in-progress features retain their approvals and can resume under their recorded workflow or use an explicit migration.
