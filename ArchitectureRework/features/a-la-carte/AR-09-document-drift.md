# AR-09 — Document drift detection

> Generated from [a-la-carte-backlog.json](../../a-la-carte-backlog.json). Edit the JSON source of truth, then run `python3 ArchitectureRework/render_backlog.py`.

- **Priority within a-la-carte:** 3
- **Horizon:** Next
- **Kind:** capability
- **Depends on:** AR-01

## Problem

Review and publishing workflows may need to detect when a document no longer matches its source.

## Build

- Select drift check and resolution operations for project documents.
- Pass drift evidence into the relevant workflow; keep any human decision with the owning capability.

## Acceptance criteria

- A changed source produces an attributable drift finding.
- A resolution action records the selected decision without treating context selection as approval.

## Deliverables

- **Drift finding contract** — JSON Schema (.schema.json). Define source versions and differences.
- **Drift checker and resolution service** — runtime source files; extension follows language decision. Detect drift and record selected resolution.

## Implementation language

**Decision:** open. Choose per capability and document-source integration.

## Source references

- [Tools/doc-drift/check_drift.py:109](../../../Tools/doc-drift/check_drift.py)
- [Tools/doc-review/project_server.py:325](../../../Tools/doc-review/project_server.py)
- [ArchitectureRework/SalvageAssessment.md](../../../ArchitectureRework/SalvageAssessment.md)

## Progress

**Current status:** not_started. [Full history](../../progress.json).

No feature decisions recorded yet.
