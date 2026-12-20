# Reporting

## When to apply [REPORT]

| Request or producer | Route | Evidence boundary |
|---|---|---|
| Ordinary answer, comparison or progress update | Reply conversationally. A table alone does not trigger a report. | Use the current conversation and authorized task context. |
| User requests a formal report or a workflow requires one, including a formal review | Apply the reading order below. | Use evidence authorized for that report. |
| User asks to turn an existing answer into a report | Use the selected reply, defaulting to the preceding assistant reply. Ask if the selection is ambiguous. | Preserve the original, facts and uncertainty. Do not rerun work, collect new evidence or infer severity. |
| Automated session metrics, Meta Review, PR reviews, dashboard panels and retrospectives | Implement these rules in the producer. No agent invocation is required. | Retain the producer's records, permissions and controls. |

## Output formats

Keep measurements in existing records. Render editable Markdown and offline, self-contained HTML
from one set of values. Prefer HTML for local readers. Preserve Markdown headings, IDs and fields
for existing consumers. In chat and GitHub use bold text badges, tables and linked evidence.
Use details where supported and ordinary headings elsewhere.

## Reading order

1. **Overview** — Lead with a one-line verdict, scale, highest-impact exception and concrete next action.
   Keep blockers and critical findings visible even after collapse all. Distinguish unknown from zero.
2. **Analysis** — Order by consequence, frequency then cost. Prefer a table for four or more comparable
   rows. Use aligned units and label estimates, dates, denominators and uncertainty. Use zero-based
   common-scale bars for magnitude, lines for change over time and diagrams for dependencies.
   Prefer a short list for unrelated actions. Remove repeated labels and decorative charts.
3. **Evidence** — Put full records, calculations, sources, impact and suggested fixes one level down.
   Link to local evidence with descriptive names. Keep enough evidence inline for offline use.

Make the first pass visual and easy to scan. Lead with one takeaway, then align comparable
records in rows with shared column labels. Use position and a shared scale to reveal rankings
and differences. Reserve concise prose for causes, uncertainty and decisions. Let readers open
a record for supporting details, and say when the source does not contain the requested detail.
Use color to reinforce assessments with an adjacent text label, including in print and for
assistive technology. Verify comprehension with real readers and record their answers and times.

## Choose a view from the reader’s question

Group records by the decision they support. Rank exceptions first, choose a view for each question and put the answer in the overview, comparisons in the analysis and source records in evidence. Use the text column for Markdown, print and accessible equivalents in HTML. Preserve the same IDs, units, order, scope and uncertainty across formats.

| Question | HTML view | Markdown or text equivalent | When to change course |
|---|---|---|---|
| Is it safe to proceed? | Labeled status and counts | Verdict, exceptions and action | Withhold success if expected evidence is missing. |
| What went wrong? | Severity-ranked findings with disclosures | Ordered exceptions and fixes | Omit empty panels. Group passing records separately. |
| What costs most? | Sorted horizontal bars from zero | Ranked values with units | Compare only like units and windows. Break equal consequence, frequency and cost by stable ID. |
| How much changed? | Signed delta beside the baseline | Before, after and difference | Omit relative change from zero or incompatible bases. |
| Is it improving? | Line or shared-scale sparklines | Ordered values and goal | Leave missing samples as gaps. Without a goal report direction only. |
| Where does it recur? | Heatmap with labeled threshold | Frequency and exact cells | Without comparable periods use counts by category. |
| What makes up the total? | Stacked bar with labeled shares | Counts, shares and total | Withhold normalized shares for overlaps or discrepancies. |
| How variable is it? | Histogram with explicit bin limits | Bin counts, median and percentiles | Without raw observations disclose unavailable statistics. |
| How far along? | Progress bar and fraction | Completed, total and remaining | Omit the bar and percent for unknown scope. |
| What remains? | Ordered checklist | Ready and waiting actions | Resolve dependencies before ranking by cost. |
| What blocks what? | Directed graph | One prerequisite per edge | For cycles name the edges and withhold execution order. |
| What happened first? | Timeline | Timestamps, offsets and IDs | Flag ambiguous ordering until offsets are known. |
| Who owns it? | Tree | Nested headings and links | Distinguish repeated labels by parent and ID. |
| Which option fits? | Comparison matrix | Aligned values and recommendation | Apply eligibility constraints before choosing the fastest. |
| Why did it happen? | Short explanation with evidence | Observation, impact, fix and trace | If the link is unproven, label the cause unknown. |
| What exactly happened? | Expandable records | Exact row and source link | Skip a chart for a single lookup. |

Use position for priority, length for magnitude, arrows for direction and labeled color for evaluated state. Mark estimates in words and with a distinct pattern. At 360 px keep current value, direction, delta and baseline visible. Collapse history unless the trend is the question. Restore focus and position on return from evidence.

### One measurement set, five questions

The same 30 durations can support distinct views because each view answers a different question. These illustrative runs are ordered and measured in milliseconds.

| Operation | Run 1 | Run 2 | Run 3 | Run 4 | Run 5 | Run 6 | Median |
|---|---:|---:|---:|---:|---:|---:|---:|
| Read | 70 | 76 | 79 | 81 | 84 | 90 | 80 |
| Build | 45 | 48 | 49 | 51 | 52 | 55 | 50 |
| Test | 35 | 38 | 39 | 41 | 42 | 45 | 40 |
| Save | 15 | 18 | 19 | 21 | 22 | 25 | 20 |
| Log | 5 | 8 | 9 | 11 | 12 | 15 | 10 |

- “Which operation takes longest?” Sort horizontal bars from zero. Read leads at 80 ms, twice Test (40 ms).
- “How widely do runs vary?” Use a histogram of the 30 durations with bins [0,20), [20,40), [40,60), [60,80), [80,100) ms. Counts are 9, 6, 9, 3, 3. The raw median is 40 ms and nearest-rank P90 is 79 ms.
- “Where do slowdowns recur?” Use a five-operation by six-run matrix with a stated `>75 ms` threshold. Read exceeds it in five of six runs. Show `5/6` and exact cells.
- “Which operation is getting slower?” Use aligned sparklines on a common scale. Read rises from 70 to 90 ms across the ordered runs. Retain all six values.
- “What was Read in run 4?” Return the exact record, `Read · Run 4 · 81 ms`, with source ID Read/R4. No chart is needed.

### Worked decisions

These controlled examples pair each situation with the result a reader should see.

| Situation | Expected decision and evidence |
|---|---|
| Parser 3/4, renderer 4/4, P4 blocks publication | **Blocked · 7/8 passed · P4 failed on empty input.** Handle empty input and rerun the parser suite before publishing. Keep P4 visible after collapse. |
| 147 passes, two blockers and one warning | Show 147/150 (98%), both blockers first, then the warning. Group passes in one disclosure. |
| All checks passed, nothing pending | Passed · 150/150 · no action required. Omit empty panels. |
| P4 expected an empty list | Link the input and trace showing the unchecked first-item lookup. Explain the exception and propose a guard. |
| Cost and retries rose together | Cause unknown. Inspect retry records before attributing cost. |
| A takes 80 ms for 10k tokens, B takes 60 ms for 14k | Under a 12k budget choose A. B exceeds the limit by 2k. |
| 410,000 to 382,000 tokens | −28,000 (↓ 6.8%). Without a goal withhold judgment. |
| Coverage 90% to 95%, failures 0 to 2 | ↑ 5 percentage points meets the 95% goal. ↑ 2 failures breaches the zero limit. Omit the relative percentage from zero. |
| Session E compared with D at 8,000 tokens | E totals 10,000 (+25%). Read 6,000 (60%), Build 3,000 (30%), Verify 1,000 (10%). Expand Read to 4,000 and 2,000. Router cost unknown. Retain the P4 verdict above in both formats. |
| Measured 382k, distinct estimated savings 48k and 12k | ≈60k potential savings (15.7%). Keep measured spend at 382k. |
| Parts sum to 11,000 against 10,000 | Flag the 1,000 discrepancy and expose rows. Withhold the stacked bar. |
| A measured 0 ms, B absent, C measured 20 ms | Plot zero, a gap and 20 ms. Never join across B. |
| No checks received | No check results available. Verify the source. Omit rate and success badge. |
| 12 of 15 tasks complete | Show 12/15 (80%). Separate three outstanding tasks from completed records. |
| 12 complete, scope unknown | Show 12 completed and total unknown. Omit percentage and bar. |
| Repair precedes retest and release | Repair is ready. Retest waits for repair and release waits for retest. |
| Parser failed, renderer passed | Parser → Publish and Renderer → Publish. Parser blocks publication. |
| Circular prerequisites | A → B and B → A form a cycle. Withhold a starting task. |
| Out-of-order events in UTC | 09:00 E01 Start → 🔴 **09:12 UTC · E02 · Failed** → 09:14 E03 Retry. |
| Fall-back hour, 01:55 failure and 01:05 retry | Order ambiguous without offsets. With −07:00 then −08:00 the retry follows by 10 minutes. |
| Two projects each have Run 1 | Nest each under its owner with distinct links and IDs. |
| Same ID arrives twice | Count a confirmed replay once. Flag conflicting duplicates and withhold any affected verdict. |
| Retry arrives while rendering | Use one snapshot for summary and details or flag the mismatch before stating a verdict. |
| Seven passes and one absent check | Report seven passes, identify and request the missing check. Withhold success. |
| Equal consequence, frequency and cost | Sort A before B regardless of arrival order. Keep evidence attached to each ID. |
| Six sessions versus a shorter window on another token basis | Label both windows and bases. Withhold the trend and mark missing attribution unknown. |

### Reconcile a supplied cost excerpt

Rank turns by total tokens. Keep fresh counts separate. Preserve all three supplied judgments of necessary work.

| Turn | Total tokens | Fresh tokens | Calls |
|---|---:|---:|---:|
| T1 | 398,689 | 49,505 | 13 |
| T2 | 314,114 | 20,482 | 7 |
| T3 | 86,721 | 1,473 | 1 |

**Unreconciled · 236,629 tokens (22.8% of headline).** The headline is 1,036,153 and the rows sum to 799,524, with 71,460 fresh tokens and 21 calls. T1 leads. The cause and provider attribution are unknown. Zero subagents were reported at compilation. The code graph was unused and missed opportunities were unmeasured.

## Components

Use Tools/reporting/report.py and report.css. The dashboard's .dash-section, .dash-table and
.dash-pill are canonical. Use deny (red) for blockers, drift (orange) for deviations,
ask (amber) for pending decisions, and ok (green) for verified success. Use neutral labels or
blue rank bars for priority. Show status and priority separately, with their source labels.

Use page(title, overview, body) with escaped HTML fragments, badge(label, tone) for plain labels,
table(headers, rows) and section(label, body) for native disclosures. Escape interpolated values.
Keep the critical summary in overview. For example, **Blocked · P1 · 2 failed imports. Retry after
repairing the input.** Follow with a section per failure showing its source row and repair.
See session_lifecycle.highlights and report.metrics for a generated example.

Make metric labels and bars summaries that reveal contributions or records. Pair statuses with
an adjacent issue disclosure. Progress opens completed and outstanding tasks. Findings open
evidence, impact and fix. Give substantial reports expand/collapse all and return navigation.
Keep scripts optional, local and small. Use semantic headings, scoped headers, visible focus,
keyboard controls, wrapping and locally scrollable tables.

## Review a report design

1. For each information group, write down the reader's question and the decision or action
   it could change. Choose a view from the matrix above. Give the first screen to the verdict,
   highest-impact issue and next action. Rank other issues by consequence, then frequency and
   cost where comparable. Keep only metrics that explain the decision, give scale or lead to evidence.
2. Give each finding or ranked item a named link or disclosure to its record or calculation.
   Keep critical findings and material uncertainty visible through collapse and filtering.
   Use short definitions for unfamiliar terms and units. Keep actions, exact values, caveats and
   evidence cues usable with keyboard, touch and scripts disabled, and in Markdown.
3. For an overview, ranking or evidence path that is new or materially changed, compare the
   current layout (when available) and two alternatives using the same records. Start with
   details closed at desktop width and 360 px. Give readers the same decision and evidence
   tasks. Record wrong answers, missed actions, elapsed time and where readers lost their place.
   Fix the affected layout and repeat with a fresh unfamiliar reader when measuring acceptance.
   Prefer correct answers and fewer missed actions, then faster answers. Use the simpler layout
   when results tie. Retain an approved output and a failing output with their review evidence.

Apply this procedure to formal agent-written and converted reports and to materially changed
automated layouts. Preserve the source facts and uncertainty in conversions. For routine
producer changes, automate collapse and filter invariants, separate status and priority labels,
resolvable evidence targets, and cross-format parity of shared facts and caveats.

## Verification

Compare totals, ranks, labels and links with source records and Markdown. Check collapsed blockers,
Tab, Enter, Space, return navigation, disabled scripts, offline loading, phone width and monochrome
print. Aim to identify outcome, top problem and next action in five seconds.
