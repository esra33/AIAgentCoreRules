# Routing and governance graph improvements

- **Priority:** Medium
- **Effort:** Large
- **Lane:** large_task
- **Depends on:** none
- **Status:** Open

## Problem

It would be good to figure out what nodes become active and what is the routing process for a given request as an explorable element in the routing and governance graph. Maybe it is something that could be tied to retrospectives since they do some graph recording? Being able to visualize how the graph was applied and what elements succeeded, failed, or were overkill could help improve the process.

The Dashboard's Routing + Governance graph shows which paths a request *could* take.
`Tools/dashboard/graph_view.py` builds those paths from MetaRouter and policy rules.
Clicking a node in `static/graph_react.js` explores connections, but a file shared by
two routes tells us little about which route an agent followed.

The session lifecycle already supplies part of the answer. `router_trace()` in
`Tools/session-lifecycle/session_lifecycle.py` collects file references for the Router
trace in `metrics.md`. It distinguishes declared imports, Read calls and inferred shell
reads, but deduplicates across the session. A second request can revisit a file without
leaving a second row. Governance decisions live separately in `Tools/governance/audit.py`'s
log, keyed by hashed session ID. Neither source tells us whether a step was worthwhile.
A retrospective is a place to record that judgment.

Today `Tools/session-lifecycle/retro_page.py` embeds token charts in `retro.html` but
renders fenced Mermaid as code. Reviewers need a compact picture of the route alongside
the findings, including missing steps and proposed changes. The picture should still
make sense when opened offline or after the rules have changed.

## Implementation checkpoint

Use this ticket across sessions. Check off tasks as they land and acceptance criteria
as they pass. At each handoff, update the table and resume notes. Keep Status Open
until all three phases pass. Record verification commands, results and retro references
in the relevant row or link to a longer record.

| Phase | Progress | Completed on | Commit(s) | Verification and retro |
| --- | --- | --- | --- | --- |
| 1. Evidence and authoring | Pending | — | — | Not run |
| 2. Retro diagrams | Pending | — | — | Not run |
| 3. Request exploration | Pending | — | — | Not run |

- **Resume here:** Start Phase 1 with the existing `## Router check` in Step 2 of
  `Skills/end-session/SKILL.md`. Define the shared fields and a sample retro before
  changing the collector or Dashboard.
- **Decision:** Require the written review from Phase 1 onward. Use retros from work
  on 0024 to validate later phases alongside controlled fixtures.
- **Outstanding issues:** No blockers recorded. Implementation has not started.

## Build

### Phase 1 — Required retro review, session evidence and Dashboard exploration

- [ ] Expand the existing Router check into a required routing and governance review
  for every new retro. Update the short template, standalone fallback and
  `Processes/CreateFeature/Phase8_Retrospective.md` guidance. Preserve the expected
  versus loaded comparison and keep the detail proportional to the lane.
- [ ] Record the initial lane, changes and reasons, actions taken, processes, skills,
  rules and tools used, routing decisions and governance checks. Distinguish requests
  for approval from actual approvals, denials and execution outcomes. Mark unavailable
  evidence explicitly and distinguish it from a confirmed absence of events.
- [ ] Define structured findings with scope, node or proposed step, assessment, rationale,
  evidence and optional proposal number. Explain effective, failed, missed or excessive
  steps and suggest improvements where warranted. Allow a review with no findings.
- [ ] Build a shared, read-only view of session evidence for the Dashboard and retro renderer.
  Start with the existing trace. Keep declared imports, explicit reads and inferred shell
  references distinct. Include time, normalized path, tool and agent provenance where
  available. Exclude raw prompts and commands from both outputs.
- [ ] Add a session picker and numbered event list to the existing graph. Selecting an event
  should focus its node and explain the evidence. Match normalized paths against graph
  sources, accounting for the basename IDs in `_file_node_id()`. List ambiguous or
  unmapped files separately. Label possible routes as candidates.
- [ ] Match audit entries by the existing session hash and rule ID (`gov:rule:<id>`).
  Keep policy decisions, tool results and retrospective judgments separate.
- [ ] Save a snapshot of the relevant nodes, edges, evidence and available router and policy
  revisions with the session. Warn when the current graph differs from the recorded
  version. Label unknown versions explicitly. Keep aggregate analytics out of scope.

### Phase 2 — Routing analysis in retrospective reports

- [ ] Surface Phase 1 findings in the Dashboard with links back to the retro.
- [ ] Add a diagram to the written review in `retro_page.render()` alongside the existing
  charts. Use the saved snapshot and findings to render a self-contained inline SVG
  limited to the relevant paths. Include a legend and text labels for effective (green),
  failed or missed (red, distinct labels), unnecessary (amber), suggested (blue) and
  unassessed or uncertain (grey). Use dashed edges for missing or proposed connections.
- [ ] Below the diagram, list findings, evidence and links to the corresponding proposal
  cards. Offer copyable Mermaid source for the same subgraph. Escape generated labels
  and keep rendering independent of a running server or remote scripts. Reuse the
  snapshot when proposal status changes regenerate the report.

### Phase 3 — Per-request exploration and expected versus observed routing

- [ ] Capture ordered events before session deduplication, preserving the existing metrics
  summary. Group by request ordinal only where transcript boundaries are reliable.
  Keep ambiguous events and audit decisions at session level. Add a request selector
  and scope findings to individual requests where supported.
- [ ] Compare observed loads with the recorded route's requirements when the route and
  applicable rules are known. Show required steps without recorded reads and additional
  reads as review candidates. Require supporting evidence before calling a step missed
  or unnecessary. Never infer a failure from an incomplete trace.

## Acceptance criteria

### Phase 1 — Evidence and authoring

- [ ] New short, standalone and Phase 8 reports include the required review. A lane
  change and approval request are distinguishable from a final lane and approval.
  A session without tracking identifies missing evidence without inventing outcomes.
- [ ] A session with no retro can be explored in the Dashboard. Its graph payload and
  exported report omit raw prompts and commands.
- [ ] A shared file does not activate every incoming route. Two files with the same basename
  cannot silently highlight the wrong node. Selecting an unmatched event still shows
  its path and source.
- [ ] A matching audit decision highlights the corresponding rule. Another session's entry
  is excluded and an ambiguous decision stays at session level. An ask or deny alone
  never labels a step failed.
- [ ] A known revision mismatch is flagged. Missing transcripts leave the available
  summary usable. Clearing the session restores search, zoom and click-to-highlight.
- [ ] Verify a new 0024 retro against the template. Test mapping, audit isolation and
  empty states in `Tools/dashboard/tests/test_dashboard_views.py` and exercise session
  selection and reset in the running Dashboard.

### Phase 2 — Retro diagrams

- [ ] A fixture with effective, failed, missed, unnecessary, suggested and unassessed steps
  renders the same labeled subgraph in the Dashboard retro and offline HTML. A reviewer
  can distinguish the steps without color, follow a finding to its proposal and copy
  the corresponding Mermaid source.
- [ ] Marking a proposal applied after a policy change updates its status while preserving
  the original diagram and evidence. Historical retros without findings still render
  with unchanged proposal counts.
- [ ] Test offline rendering, proposal links and snapshot reuse in the session-lifecycle
  suite. Check a Phase 1 retro in both the Dashboard and standalone HTML.

### Phase 3 — Request exploration

- [ ] With a known route, an unobserved required read and an extra read appear for review
  without automatic verdicts. With an unknown route, no required path is invented.
- [ ] In a two-request fixture where both requests read the same file, each selection shows
  its own read in order. Switching requests clears prior highlights. A declared import,
  a shell reference and a Read call are visibly distinct.
- [ ] A finding marking a read as overkill appears only for the relevant request.
  Unreliable boundaries leave events at session level with an explanation.
- [ ] Test request grouping and unchanged metrics in the session-lifecycle suite.
  Verify request switching and reset in the running Dashboard.
