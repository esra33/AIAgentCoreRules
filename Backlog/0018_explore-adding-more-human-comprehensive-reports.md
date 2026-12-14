# Explore adding more human comprehensive reports

- **Priority:** High
- **Effort:** Large
- **Lane:** large_task
- **Depends on:** none
- **Status:** Open

## Problem

We should try to compress information in our reports to a standardized format that allows for
quick scanning by a human engineer and being able to dig into details if needed be.

We should consider taking advantage of how the human brain encodes and detects patterns by using
shapes, colors and short paragraphs, bullet points, graphs and task lists and using highlights.

Instead of long walls of text for everything that can make reading and parsing the report a
daunting task.

Confirmed against the live tooling — this repo's human-facing reports are inconsistent, not
uniformly bad:

- `Tools/dashboard/static/review_ui.css` already defines a reusable scannable vocabulary:
  `.dash-table`, `.dash-pill` (color-coded `drift`/`deny`/`ask`/`ok` variants), `.dash-section`,
  and `.rg-node.kind-*` color-coded graph nodes (from Backlog 0009's React Flow adoption). This
  vocabulary is used well in `Tools/dashboard/retros_view.py` (pending/applied/skipped pills) and
  `Tools/dashboard/backlog_view.py` (priority/status pills), but is absent from
  `Tools/dashboard/sessions_view.py`, which renders sessions and active features as plain
  `.dash-table` rows with no pills at all.
- `Processes/MetaReview.md` already produces a chip/table/chart-based HTML report
  (`<date>_MetaReview.html`: headline figures, a tokens bar chart, findings tagged with a "kind
  chip" + evidence line, a follow-through table) — but its sibling
  `<date>_Tickets.md` is plain Markdown field blocks (`### MR-<date>-<NN> · P<n> · title` with
  Repo/files, Problem, Change, Done when, Status sub-fields per ticket) with no visual hierarchy
  beyond headings — a wall of near-identical field labels once there are more than a handful of
  tickets.
- `Tools/session-lifecycle/session_lifecycle.py`'s per-session `metrics.md`
  (`compile_metrics`/`breakdown_lines`, ~lines 600–700) is pure GFM tables (token breakdown,
  missed-index opportunities, router trace, lane/work-type history) with no severity/priority
  highlighting — every row reads as equally important even when, e.g., one missed-index line
  dwarfs the rest in token cost.
- `Tools/session-lifecycle/retro_page.py`'s `render()` (~line 475) is the one spot in
  session-lifecycle with real visual structure already: a progress bar plus a status badge per
  proposal.
- `Skills/pr-review/SKILL.md`'s Report section already defines a structured `finding:` schema
  (file_line, tag, issue, why, ideal_fix, severity) grouped by file and ordered by severity, and
  a scorecard — scannable at the schema level, but the skill does not mandate a rendered
  format, so findings are emitted as Markdown prose/bullets rather than the table/badge
  vocabulary the dashboard already has.
- No existing rule prescribes this: `Rules/ChangeClassification.md` and
  `Processes/Templates/TDD_Template.md` use "scannable" only for a TLDR line, and
  `Documentation/20_Dashboard.md` / `12_DocReview.md` / `07_SessionTracking.md` document pills as
  they already exist, but nothing mandates scannable formatting for `metrics.md`, `_Tickets.md`,
  or finding output. This item is net-new guidance, not a duplicate of something already stated.

## Build

- Add a short rule file (or a section in an existing always-loaded rule, e.g. alongside
  `[[CoreTags]]`'s `[TRIM]`) codifying the scannable-report vocabulary this repo already has in
  practice: lead with a short TLDR/headline block, use tables over prose for anything with more
  than ~3 comparable rows, use a severity/priority pill or badge instead of a prose adjective
  when one already exists in the data (priority, severity, status), and keep full detail
  one level down (a detail panel, a collapsible section, or a second file) rather than inline
  in the summary. Ground it in the dashboard's existing `.dash-pill`/`.dash-table`/`.dash-section`
  CSS primitives as the canonical vocabulary, so new reports reuse rather than reinvent it.
- `Tools/dashboard/sessions_view.py` (lines ~59–113): add status/work-type pills to the
  sessions and active-features tables, matching the pill pattern already used in
  `retros_view.py` and `backlog_view.py`, so this tab is no longer the plain-table outlier.
- `Processes/MetaReview.md`'s `<date>_Tickets.md` generation step: add a short summary table
  at the top (ticket ID, priority, one-line title, status) before the full per-ticket field
  blocks, so an engineer can triage at a glance before reading every block in full.
- `Tools/session-lifecycle/session_lifecycle.py`'s `metrics.md` generation
  (`compile_metrics`/`breakdown_lines`): surface the highest-cost missed-index opportunity and
  router-trace anomaly as a short callout above the tables, rather than leaving every row at
  equal visual weight.
- `Skills/pr-review/SKILL.md`'s Report section: make the rendered output format explicit
  (e.g. a per-file table with a severity badge column, ordered by severity) instead of leaving
  the existing `finding:` schema to be turned into prose at the model's discretion.
- Treat `Tools/doc-review/` (`doc_review.py`, `pr_notes.py`) as out of scope for this pass — it
  is a live preview/comment server and JSON round-trip store, not a standalone generated
  document, so it has no wall-of-text problem to fix here.
- Follow `[[MetaRouter]]`'s `[DELEGATE]` guidance for the audit itself: survey each surface above
  for its current format before editing it, in one message of independent read-only agents, same
  as this backlog item's own research was done.

## Acceptance criteria

- A new rule file (or section) states the scannable-report vocabulary (TLDR-first, tables over
  prose, pills/badges for existing severity-or-status data, detail one level down) and is loaded
  for at least the lanes that generate these reports (MetaReview, session lifecycle, dashboard).
- `Tools/dashboard/sessions_view.py`'s sessions and active-features tables render status/work-type
  pills using the existing `.dash-pill` CSS classes, visually consistent with `retros_view.py`
  and `backlog_view.py`.
- A `/generate-meta-review` run's `<date>_Tickets.md` output includes a summary table before the
  per-ticket detail blocks, verified against a real run with at least 3 tickets.
- A session's `metrics.md` surfaces its highest-cost missed-index/router-trace item as a callout
  above the existing tables, verified against a real session with at least one missed-index
  opportunity.
- `/pr-review`'s rendered findings output follows the new explicit table/badge format rather than
  free-form prose, verified against a real or sample PR with mixed-severity findings.
- `Tools/dashboard/tests/test_dashboard_views.py` and the session-lifecycle test suite still pass
  after the formatting changes.

## Resolution · 2026-12-13

CoreTags now requires Rules/Reporting.md. Tools/reporting supplies offline HTML components.
Session metrics retain the Markdown tables and open HTML first. Dashboard sessions and features
use the existing pills. Meta Review and PR review specify ordered summaries and linked detail.

- Local evidence under GitIgnoreReports/MetaReviews/ (private and untracked). The Nov 26–Dec 12
  review covered six retros and 20,655,919 compiled tokens. All three 2026-12-12_Tickets.md
  summary rows matched their blocks. Checked local report links and proposal dispositions.
- 0018/metrics.* replays the C# grep in StoryEngine 01a24d04 against the missed-opportunity
  estimator. Its 290 estimated result tokens fall below the 800-token index allowance, so the
  single opportunity costs zero estimated tokens. The ranking test separately checks 1,100
  against 42. 0018/router/ verifies the Bash-only Phase1_IntakeDiscovery reference in 01a26c11.
  No router token measurements exist. Only unconfirmed references are flagged.
- 0018/pr.md reviews a mixed sample with a reproduced empty-input exception and a file lifetime
  issue. Checked collapsed blocker visibility in pr.html. The first screen names the verdict,
  problem and action in all three examples. Five seconds is a design target, not a timed study.
- Chromium offline at 360px with scripts on and off passed native keyboard disclosure and
  return navigation. Checked expand/collapse all with scripts, print foreground and overflow.
  Passed 94 dashboard, 145 lifecycle and 3 renderer tests with isolated dashboard settings.

## Second iteration · Cognitive reporting standard

Initial implementation **`79e6d57`** · Standardize interactive reports and session metrics (0018).
The resolution above records that pass. Reopening extends its scope. The following investigation
and plan reconstruct the expanded proposal from the approved outline and the repository baseline.
Only this ticket changes now. All new requirements below are for future implementation.

**Decision to support** — Can an engineer identify the outcome, the most consequential exception
and what to do next, then verify each claim without reading the entire session? Preserve the
source records and the ability to edit, search, diff and share the Markdown.

## Investigation

### 1. How the brain processes information

Readers extract visual features, group marks into objects, direct attention and interpret what
they see using expectations and learned categories. These processes interact. A reviewer looking
for a failure may scan the status column first, while a maintainer investigating cost looks for
the longest bar. Neither should have to reconstruct the verdict from separate tables.

Give both readers stable landmarks. Start with “Blocked · 1 failing check · repair the parser”,
place aligned comparisons below it and keep the failing input beside the proposed repair.
This is a design inference from the attention and grouping research below, not a measured reading time.

### 2. Preattentive processing and visual attention

A distinctive hue, orientation or size can stand out among otherwise similar marks. Finding a
combination such as a red triangle among red circles and blue triangles can require directed
search. Context and the number of competing signals matter.
[Treisman and Gelade, 1980](https://pubmed.ncbi.nlm.nih.gov/7351125/) describe this distinction.

Reserve the strongest accent for the exception. In a table of twenty checks, put the failed
check first, label it **Failed** and accent its badge. Keep the nineteen passes quiet. Never
require readers to intersect a color legend with an icon legend to discover a blocker.

### 3. Gestalt principles and perceptual grouping

[Wagemans et al., 2012](https://pubmed.ncbi.nlm.nih.gov/22845751/) review how proximity,
similarity, continuity, connectedness, common regions and figure–ground separation organize perception.

- Put a count, unit and denominator together. Leave more space between unrelated metrics.
- Give comparable rows the same alignment and style. Enclose a finding and its evidence together.
- Draw continuous directed links only for actual dependencies. Nearby nodes need not be related.
- Keep backgrounds quiet. A heavy grid can compete with the very outlier it should help locate.

### 4. Working memory and chunking

[Cowan, 2001](https://pubmed.ncbi.nlm.nih.gov/11515286/) finds a capacity near four chunks
under constrained conditions. Expertise and grouping affect what counts as a chunk. Four is
no universal limit on rows, charts or decisions.

Group a session into outcome, checks, cost and follow-up. Show “8,000 → 10,000 tokens (+25%)”
on one line so readers can compare without remembering another page. Repeat units and relevant
baselines at the point of use. Use a short action list for unrelated tasks and a table when
four or more records share fields.

### 5. Choosing the correct visual representation

**Encoding hierarchy for quantitative comparison** — Prefer position on a common scale, then
length from a shared baseline. Angle and area usually permit coarser estimates. Use lightness
for broad patterns and hue for categories. Always supply numbers when exact differences matter.
This practical ordering depends on the task and display. See
[Heer and Bostock, 2010](https://hci.stanford.edu/publications/2010/crowd-perception/heer-chi2010.pdf)
for experimental comparisons of spatial judgments.

#### Visualization selection matrix

| Reader question | Data needed | Preferred display | Static fallback or guardrail |
|---|---|---|---|
| Can I proceed? | Verdict, reason, action | Headline and labeled badge | Bold verdict and instruction |
| Which records differ? | Comparable fields | Aligned sortable table | Same default order and row IDs |
| Which costs most? | Same unit and period | Ranked horizontal bars | Exact values, common zero |
| What changed? | Paired comparable observations | Before, after and signed delta | State baseline, omit percent at zero baseline |
| Is cost rising? | Ordered observations | Line or sparkline | Dated values, gaps for missing runs |
| Where do failures cluster? | Two dimensions and counts or rates | Labeled heatmap | Numeric matrix with legend and denominators |
| How much is done? | Completed and known total | Progress bar | Count and remaining checklist |
| What makes up the total? | Disjoint parts of a whole | Stacked bar for composition | Table of parts, total and shares |
| What blocks delivery? | Directed prerequisites | Dependency graph | Edge list and blocked reason |
| Which findings need action? | Severity, location, fix | Ranked rows with disclosures | Linked detail headings |

### 6. Techniques for AIAgentCoreRules

Examples use synthetic data. Each visual answers a different question.

**Inline bars** compare session costs on a shared 10,000-token scale. One block represents
1,000 tokens. Keep the exact label even when rounding a bar to character cells.

```text
Read    ██████░░░░   6,000 tokens   60%
Build   ███░░░░░░░   3,000 tokens   30%
Verify  █░░░░░░░░░   1,000 tokens   10%
```

**Heatmap** of failed checks by suite and run. Each observed cell covers four checks.
Use increasing lightness contrast in HTML and retain counts in every medium.
Here · means zero, ░ one, ▓ two or more, and — unobserved.

| Suite | Run A | Run B | Run C |
|---|---:|---:|---:|
| Parser | · 0 | ▓ 2 | ░ 1 |
| Renderer | — | · 0 | · 0 |

Investigate the parser first. If suite sizes differ, compare rates with counts and denominators.

**Sparkline** — Sessions A–E, oldest first, thousands of tokens, `▁▃▂▅█` (4, 6, 5, 8, 10).
The last run rose 2,000 tokens. Use a shared range across comparable rows. Split a line at
missing samples and show a single observation as a number.

**Dependency graph** — An arrow means “must complete before”. Both prerequisites must pass.

```text
Parser check [Failed] ──→ Publish [Blocked]
Render check [Passed] ──→ Publish [Blocked]
```

Publish is one node with two incoming edges. Link each node to its check. Provide the same
edges as text, flag cycles and label unresolved references instead of guessing an order.

**Interactive elements** — Selecting “Read · 6,000 tokens” reveals contributing operations.
Selecting “Failed · 1” shows the failed check and a clear-filter control. Show “1 of 8 checks”
while filtered. Sorting by cost preserves IDs and the global verdict. A progress disclosure
lists completed and outstanding work. Keep the unfiltered records available without scripts.

### 7. Standardized visual vocabulary

Retain the dashboard primitives `.dash-section`, `.dash-table` and `.dash-pill`. Use the
same meanings in offline HTML and bold source labels in Markdown, chat and GitHub.

| Meaning | Tone | Example | Reader response |
|---|---|---|---|
| Blocking or P1 | deny · red | **Failed** | Inspect cause and repair |
| Deviation | drift · orange | **Over budget** | Compare against stated limit |
| Decision or P2 | ask · amber | **Pending** | Identify decision and owner if known |
| Verified success | ok · green | **Passed** | Inspect proof if needed |
| Type, P3 or missing data | neutral | **Unknown** | Check coverage before concluding |

Keep priority and status in separate fields. P1 alone does not prove failure. Preserve unfamiliar
labels with neutral styling. Use ↑ and ↓ only with signed changes and units. A rise in coverage
and a rise in failures have different consequences. Use checkboxes for actionable work only.

### 8. Progressive disclosure

Adapt [Shneiderman’s overview, filtering and detail model](https://vis.csail.mit.edu/classes/6.859/readings/pdfs/Shneiderman-TheEyesHaveIt.pdf)
to three reading depths.

1. **Overview** always shows scope, verdict, blockers, largest relevant exception and next action.
2. **Analysis** shows ranked comparisons, trends and active filters. Link each summary to its records.
3. **Evidence** gives source IDs, calculations, uncertainty, impact and repair. Provide a route back.

Use native disclosures, expand/collapse all and return navigation in HTML. In Markdown use stable
headings and links. Opening evidence should preserve the reader’s place. Collapse, filtering and
printing must never hide a blocker from the overview.

### 9. Complete illustrative session report

> **Session E · Blocked · 7 of 8 checks passed.** Parser check P4 rejected empty input.
> Repair empty-input handling and rerun P4 before publishing. Cost reached 10,000 tokens,
> up 25% from D. All records below are fictional.

**Scope** — 13 Dec 2026, 09:00–09:30 UTC · reporting change · checks and token usage.
Router token cost is unknown. No router measurement was collected.

| Suite | Passed | Failed | Status | Evidence |
|---|---:|---:|---|---|
| Parser | 3/4 | 1 | **Failed** | [P4 and parser results](#session-e-evidence) |
| Renderer | 4/4 | 0 | **Passed** | [Renderer results](#session-e-evidence) |

**Cost** — A–E `▁▃▂▅█` · 4k, 6k, 5k, 8k, 10k tokens. Read accounts for 60%.
[Inspect cost records](#session-e-evidence).

| Operation | Tokens | Share | Relative to total |
|---|---:|---:|---|
| Read | 6,000 | 60% | ██████░░░░ |
| Build | 3,000 | 30% | ███░░░░░░░ |
| Verify | 1,000 | 10% | █░░░░░░░░░ |
| Total | 10,000 | 100% | ██████████ |

**Follow-up** · 1 of 3 tasks complete

- [x] Reproduce P4 with an empty input.
- [ ] Return an empty result and rerun the parser suite.
- [ ] Publish after both suites pass.

#### Session E evidence

- P1–P3 passed. P4 expected an empty list and observed an exception at the first item lookup.
  The report cannot render empty sessions. Guard the lookup and retain the failing case as a test.
- R1–R4 passed keyboard, offline, print and narrow-width checks. Publication requires P and R.
- Read records E1 and E2 used 4,000 and 2,000 tokens. E3 build used 3,000 and E4 verification
  used 1,000. Change from D equals (10,000 − 8,000) / 8,000 = 25%. No router estimate is added.

[Return to session overview](#9-complete-illustrative-session-report)

### 10. Anti-patterns and accessibility

Avoid rainbow status tables, unlabeled icons, decorative gauges, 3D charts, truncated bar axes,
independently scaled comparisons, hover-only evidence and nested panels that conceal urgent work.
Never turn missing data into zero, infer causality from a trend or invent a severity for emphasis.

Apply [WCAG 2.2](https://www.w3.org/TR/WCAG22/) to the rendered output. Target at least 4.5:1
contrast for ordinary text, 3:1 for large text and 3:1 for essential graphical cues against
adjacent colors. Provide semantic headings, scoped headers, accessible control names, visible
focus and keyboard operation. Announce filter counts. Hide decorative glyphs from screen readers
when equivalent text is present. Support reduced motion, zoom, local table scrolling and
monochrome print with expanded evidence. Verify meaning with color and scripts disabled.

## Gap analysis · initial implementation versus investigation

Compare against `79e6d57` and the dated evidence above. “Missing” refers to the shared reporting
path. Individual dashboard or review views may already provide a specialized equivalent.

| Capability | State | Evidence and remaining work |
|---|---|---|
| Overview, analysis, evidence and status meanings | Implemented | `Rules/CoreTags.md` loads `Rules/Reporting.md`. Retain the reading order and palette. |
| Sessions and active features | Implemented | `Tools/dashboard/sessions_view.py` adds pills. Keep existing filters and labels. |
| Ticket triage and PR findings | Implemented | `Processes/MetaReview.md` and `Skills/pr-review/SKILL.md` specify summary rows and detail. Preserve field contracts. |
| Session exceptions | Implemented | Lifecycle highlights rank missed opportunities and flag unconfirmed references. Router cost remains unknown. |
| Offline interaction | Implemented | `page` and `section` supply native disclosures, bulk controls and return navigation. |
| Visual selection and cognitive rationale | Partial | Rule names bars, lines and diagrams. Add the decision matrix, rationale, limits and worked examples. |
| Common rendering and drill-down | Partial | `bar` and `finding` exist, but `metrics(lines)` parses formatted Markdown into sections. It cannot reliably recover record relationships. |
| Consistent application | Partial | Review instructions describe output. Individual generators and panels still choose markup and evidence links independently. |
| Verification | Partial | First pass tested examples and browser behavior. Add repeatable parity, accessibility and interaction fixtures across surfaces. |
| Catalog and generation procedure | Missing | No shared end-to-end selection, validation and fallback procedure covering the full matrix. |
| Advanced comparisons | Missing | No shared heatmap, sparkline, dependency view or coordinated sorting and filtering in `Tools/reporting/report.py`. |

## Second iteration implementation plan

### 1. Centralize the standard

Extend `Rules/Reporting.md` under the existing [REPORT] entry point. Keep the always-loaded
instruction short. Put the full matrix, encoding hierarchy, vocabulary, worked session, misuse
examples and acceptance checklist in one linked reference. Link to it from producers and
`Documentation/{07_SessionTracking,08_Commands,09_CodingRules,20_Dashboard}.md`.
Describe which requirements apply to generated files, dashboard panels and text-only responses.
Keep existing output names, privacy boundaries, machine-readable fields and report locations.

### 2. Make the generation procedure mandatory

For every human-facing report, including agent-authored reviews:

1. Identify the reader, decision, scope, time window, source records and delivery medium.
2. Normalize once. Retain stable IDs, original labels, units, denominators, timestamps, source
   links and measured/estimated/unknown distinctions. Exclude private transcript content.
3. Reconcile totals and coverage. Rank by consequence, frequency, cost and stable ID for ties.
   Keep unknown costs separate. Report inconsistent inputs explicitly.
4. Write the overview with a verdict, scale, blockers, leading exception and next action.
   Say when no action is needed or evidence is insufficient.
5. Select the simplest applicable matrix row per question. Omit unsupported comparisons.
   Give every figure an exact text equivalent and every finding a path to evidence and a fix.
6. Render from the same values. Keep editable Markdown and self-contained offline HTML where
   supported. Preserve existing text-only and dashboard delivery contracts.
7. Validate against the source, inspect the collapsed and static views, then record the output
   paths, checks and any limitations. Do not report success for an unverified result.

### 3. Extend the visualization catalog and shared renderer

Build on `Tools/reporting/report.py` and `report.css`. Define a small in-memory report model
for overview, groups, ordered records, measures, series, edges and evidence targets. Adapt
existing records at the producer boundary. Avoid a second persistent metrics store.

- Document each component’s question, required inputs, scale, ordering, interaction, accessible
  name, text fallback and empty state. Supply one normal and one boundary example per component.
- Reuse page, badge, section, table, bar and finding. Add delta, progress/checklist, composition,
  sparkline, heatmap and directed dependency components. Use local CSS or inline SVG with
  accompanying numbers and edge lists. Reuse existing dashboard graph facilities where appropriate.
- Generate stable unique anchors. Escape source strings, validate link destinations and keep
  trusted markup separate. Provide optional local sorting, filtering, reset and disclosure
  controls. Avoid external fonts, scripts, network requests and new runtime dependencies.
- Keep existing callers working during migration. Test zero maxima, absent denominators,
  incomplete series, duplicate labels, long paths, cycles and unavailable evidence.

### 4. Integrate in order

| Surface | Change | Preserve and verify |
|---|---|---|
| `Tools/session-lifecycle/session_lifecycle.py` | Build structured values before formatting. Connect cost bars and anomalies to contributing rows. | `metrics.md`, `metrics.html`, headings, ranking, HTML-first opening and Markdown fallback |
| `Processes/MetaReview.md` and `session_meta_report.py` | Apply the procedure to overview, session comparisons and ticket links. Use trends only for comparable windows. | SessionAnalysis, MetaReview and Tickets filenames, IDs, dispositions and field blocks |
| `Skills/pr-review/SKILL.md` | Map verdict, scorecard and per-file findings to the vocabulary. Link each location to evidence, impact and fix. | Existing finding schema, visible blockers and readable GitHub output |
| Dashboard sessions, backlog and retros views | Reuse tones and disclosure behavior. Add comparisons only where records support a decision. | Existing navigation, filters, graph behavior and source labels |
| `Tools/session-lifecycle/retro_page.py` | Align progress and proposal status with the catalog. Expose outstanding actions. | Proposal IDs, controls and saved decisions |

Keep `Tools/doc-review/` outside this iteration. Do not introduce telemetry to fill missing values.

### 5. Verification and acceptance criteria

Retain the original acceptance criteria. Require the following additional evidence before closure.

- [ ] A new author can follow [REPORT] from source selection through validation using the linked
  catalog. Each matrix row has a worked example and a readable static equivalent.
- [ ] Render session E in both formats. Verify 7/8, 10,000, +25%, 60%, unknown router cost,
  all evidence targets and the P4 action. Test empty, all-pass, tied, missing and hostile inputs.
- [ ] Repeat the original real-data checks with a session containing a missed opportunity,
  a review with at least three tickets and a mixed-severity PR. Compare every summary to its
  records. Check an actual dashboard filter and a retro decision round trip in isolated fixtures.
- [ ] Run unittest discovery from the repository root with `python3 -B -m unittest discover -s`
  followed separately by `Tools/reporting`, `Tools/session-lifecycle/tests` and
  `Tools/dashboard/tests`. Set `DASHBOARD_CONFIG_DIR` to a fresh temporary directory for the
  dashboard suite. Record commands, counts and failures. Check changed producer tests too.
- [ ] Inspect offline HTML at desktop and 360 px, with scripts on and off. Test Tab, Enter,
  Space, focus return, reset, collapsed blockers, screen-reader names, contrast, 200% zoom,
  monochrome print, link resolution and absence of remote requests.
- [ ] Ask a reader to name outcome, main issue and next action from the overview. Record what
  they found and how long it took. Treat five seconds as a design target. Record an unperformed
  check as unverified. Keep private examples under the ignored reports root.

### 6. Repository workflow and sequencing

1. **Scope and baseline.** Start via MetaRouter and `Processes/LargeTask.md`. Confirm the lane
   against the actual system count and session size. If feature-sized, follow the feature
   workflow before coding. Run the original read-only surface audit, locate existing helpers
   and consumers, capture baseline outputs and document risks, file changes and tests in the
   session plan. Obtain implementation approval. This ticket update approves documentation only.
2. **Standard and fixtures.** Establish the central reference, procedure and expected example
   outputs. Verify navigation and compatibility with existing schemas.
3. **Renderer and adoption.** Add tested components incrementally, migrate session metrics first,
   then review outputs and dashboard/retro views. Compare old and new records after each migration.
   Keep each step independently testable and retain the prior output path until parity is proven.
4. **Verify and close.** Sync documentation, run the checklist, review the diff and record
   evidence, limitations and implementation commit in a new dated resolution. Preserve the first
   resolution. Close only after acceptance and the applicable repository review and session steps.
