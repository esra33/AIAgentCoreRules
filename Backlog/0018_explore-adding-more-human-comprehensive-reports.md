# Explore adding more human comprehensive reports

- **Priority:** High
- **Effort:** Large
- **Lane:** large_task
- **Depends on:** none
- **Status:** Resolved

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
