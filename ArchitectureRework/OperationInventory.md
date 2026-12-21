# Existing operation inventory — selective adoption index

**Status:** Point 2 source catalog. Snapshot: repository `efd9281` (2026-12-20), before the rework documents. Paths and line numbers are repo-root-relative **partial-read anchors**. They identify an operation's entry point, not every dependency or a decision to transfer its Python implementation. Read the selected function, its called helpers, and relevant tests when a capability actually needs it.

**Scope:** Public CLI commands, importable domain operations, and local HTTP routes with an observable contract. Private helpers and test methods are intentionally excluded. The engineer-facing dispatcher is in `Tools/command_catalog.py:6`; several direct tools are intentionally outside it (`:81-88`), so the tables include both.

## Feature state and collaboration

| Operation | Partial-read anchor | Observable behavior / selection note |
|---|---|---|
| List features | `Tools/feature-state/feature_state.py:183` | Compact summaries, including legacy/malformed entries; useful for a feature discovery capability. |
| Load feature state | `Tools/feature-state/feature_state.py:169` | Read and validate `state.json`; the CLI mapping at `:464` offers sectioned output. |
| Create feature state | `Tools/feature-state/feature_state.py:276` | Refuses existing state or legacy progress; consider only with a feature lifecycle capability. |
| Preview or apply migration | `Tools/feature-state/feature_state.py:291` | Historical-state migration operation; use only for a specifically chosen state transfer. |
| Update checkpoint or integration list | `Tools/feature-state/feature_state.py:335`, `:347`, `:352` | Revision-checked mutation; phase-specific fields and statuses. |
| Advance gate | `Tools/feature-state/feature_state.py:359` | Named engineer confirmation, report evidence, workflow transition, and duplicate-gate checks. Review ownership before adopting. |
| Close or reopen feature | `Tools/feature-state/feature_state.py:385` | Status transitions and history. |
| Register phase/milestone reports | `Tools/feature-state/feature_state.py:394`, `:407` | Feature-local artifact references. |
| Link diagrams and record PR, batch, artifact, task | `Tools/feature-state/feature_state.py:418`, `:424` | Feature-specific metadata mutations. |
| Render progress projection | `Tools/feature-state/feature_state.py:246`, `:446` | Human-readable Markdown from authoritative state. |
| Feature-state CLI mapping | `Tools/feature-state/feature_state.py:464` | Current command/input/output contract for the operations above. |
| Create blackboard | `Tools/blackboard/blackboard.py:82` | Per-project board ID and metadata. |
| Post blackboard entry | `Tools/blackboard/blackboard.py:105` | Append `finding`, `status`, `question`, `blocker`, or `commit` entry with optional reference. |
| Read filtered blackboard entries | `Tools/blackboard/blackboard.py:125` | Filters by chunk/kind/time before limiting results. |
| List or close blackboards | `Tools/blackboard/blackboard.py:154`, `:186` | Discover boards and mark a board closed. |
| Read, add, reply, or change review thread | `Tools/doc-review/sidecar_store.py:30`, `:35`, `:50`, `:57` | Actor-specific review statuses and thread/reply model; lock and atomic replace at `:72-96`. |

## Code, diagrams, and local review servers

| Operation | Partial-read anchor | Observable behavior / selection note |
|---|---|---|
| Code graph status and schema validation | `Tools/code-graph/graph_db.py:37`, `:72` | Read-only SQLite schema contract. |
| Search type/member graph | `Tools/code-graph/graph_db.py:87`, `:204`, `:226`, `:324` | Search, type detail, relationship graph, assembly tree. Select each query separately. |
| Code Graph HTTP reads and refresh | `Tools/code-graph/graph_server.py:44`, `Tools/code-graph/refresh_job.py:30` | Browser/API facade and controlled index refresh. |
| Parse and edit Mermaid diagram | `Tools/mermaid-graph/diagram.py:29`, `:119` | Domain operations independent of the HTTP handler. |
| Read, parse/edit, and save Mermaid via HTTP | `Tools/mermaid-graph/server.py:92`, `:127`, `:151` | Editor routes; saving uses revision conflict and same-origin checks at `:120-170`. |
| Launch Mermaid editor | `Tools/mermaid-graph/launcher.py:38` | Local browser lifecycle; adopt only with a diagram UI. |
| Feature Review page, state, and source reads | `Tools/doc-review/review_server.py:1263`; `Tools/doc-review/project_server.py:207` | Generic preview plus project-scoped state and artifact sources. |
| Create/comment/reply/change review status | `Tools/doc-review/review_server.py:1300`, `:1311`, `:1327` | Browser API around review thread operations; select separately from page rendering. |
| Resume feature/task or complete task | `Tools/doc-review/project_server.py:287`, `:310`, `:367` | Agent launch and task progress actions; inspect host and feature-state dependencies. |
| Republish or resolve document drift | `Tools/doc-review/project_server.py:297`, `:325`, `:335`, `:346` | External publication and drift actions; permission and human-decision boundaries differ. |
| Feature Review preview lifecycle | `Tools/doc-review/preview_control.py:46`, `:54`, `:82`, `:152` | List/start/status/stop controls around the local server. |
| Dashboard page, state, usage, source, and tool-help reads | `Tools/dashboard/dashboard_server.py:140`, `:174` | Existing human-facing view and query contracts; related functions extend this capability. |
| Dashboard configuration read/write | `Tools/dashboard/dashboard_server.py:209`, `:230` | Launch settings with request-origin and size checks. |
| Dashboard backlog read/create/disregard/remove | `Tools/dashboard/dashboard_server.py:221`, `:418`, `:442`, `:460` | Backlog view and mutation operations. |
| Dashboard agent launches and retrospective compile | `Tools/dashboard/dashboard_server.py:351`, `:378`, `:388`, `:398` | Host launch and reporting actions, not domain operations of the HTTP handler. |
| Dashboard documentation drift actions | `Tools/dashboard/dashboard_server.py:316`, `:326`, `:337` | Resync and confirmation routes. |
| Dashboard lifecycle | `Tools/dashboard/dashboard_control.py:23`, `:62`, `:126` | Identity, stop and CLI control. |
| Unity C# index, typecheck, usages, source, lint | `Tools/unity-tools/unity.py:12`; `Tools/unity-tools/_index_engine.py:767`; `Tools/unity-tools/_typecheck_engine.py:161`; `Tools/unity-tools/_usages_engine.py:71`; `Tools/unity-tools/unitysource.py:470`; `Tools/unity-tools/cslint.py:183` | Project-specific verification and lookup operations. Tool purposes are summarized in `Tools/unity-tools/README.md:54-75`; select only for a Unity/C# package. |
| Link TDD tasks to class diagram nodes | `Tools/link-diagram-tasks/link_diagram_tasks.py:75` | Dry-run mapping, optional revision-checked apply; feature/TDD-specific. |

## Project, governance, session, and document operations

| Operation | Partial-read anchor | Observable behavior / selection note |
|---|---|---|
| Resolve project paths | `Tools/setup/project_config.py:231` | `config get` and project path validation. |
| Check/install integration, prepare/list worktrees | `Tools/setup/install.py:314`, `:351`, `:400`, `:415`, `:606` | Layer discovery, dry run, conflict preservation and host wiring. Current CLI route at `Tools/command_catalog.py:14-15,38-42`. |
| Evaluate governance policy | `Tools/governance/policy_engine.py:20`, `:55` | Policy loading and deny/ask matching. Current Claude hook at `Tools/governance/policy_hook.py:34` is a separate host adapter. |
| Verify capability registry | `Tools/setup/validate_capabilities.py:74` | Detect missing metadata rows; relevant to future plugin registry design. |
| Record and compile session lifecycle | `Tools/session-lifecycle/session_lifecycle.py:1984` | Public hook, set, note, compile, retro, statusline and feature commands; inspect only the chosen command branch. |
| Build and launch host agent command | `Tools/session-lifecycle/resume_launch.py:138`, `:154`, `:164` | Current model choice, CLI command and terminal launch; a reference for a future runner adapter. |
| Check, publish and inspect publication | `Tools/publish/publish.py:44`, `:153`, `:306` | Request validation, resumable journal and CLI actions; publication authorization stays separate from context selection. |
| Render reports | `Tools/reporting/report.py:21`, `:72` | Badges, findings, tables and self-contained HTML; select components needed by a report producer. |
| Build and query semantic index | `Tools/semantic-search/index_build.py:30`, `Tools/semantic-search/_lookup_engine.py:72` | Optional Ollama-backed index and ranking. |
| Check/confirm documentation drift | `Tools/doc-drift/check_drift.py:109`, `:181` | Drift report and explicit human confirmation. |
| Export docs and convert wikilinks | `Tools/docs-export/export_confluence.py:39`, `Tools/wikilink-converter/wikilink_converter.py:117` | Confluence-oriented transformations. |
| Check/store/forget/list image descriptions | `Tools/deimagify/deimagify.py:72`, `:156` | Description cache operations. |
| Analyze sessions and token usage | `Tools/session-analysis/session_meta_report.py:933`, `Tools/session-support/session_monitor.py:2234`, `Tools/session-support/session-support:119` | Reports and monitor across supported agent transcripts; host compatibility must be checked per operation. |
| Start a new desktop session or popup | `Tools/new-session/new_session.py:159`, `Tools/popup/popup.py:176` | Host/OS-specific interaction utilities. |
| Find repeated rule text or correction candidates | `Tools/tag-candidates/tag_candidates.py:351`, `Tools/correction-candidates/correction_candidates.py:199` | Advisory analysis over Markdown or transcripts. |
| Render static Mermaid preview | `Tools/mermaid-preview/mermaid_preview.py:20` | Thin static document preview entry point. |

## How to use this index

For each proposed capability, choose only the operations it needs. Read the listed entry point and its immediate dependencies, identify the useful behavior and its existing tests, then decide whether to wrap the current implementation or implement the desired behavior in the chosen language. Choose any data or caller migration separately. Do not copy a whole tool directory because one operation was useful.
