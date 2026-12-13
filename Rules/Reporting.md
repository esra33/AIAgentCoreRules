# Reporting

[REPORT] applies to human-facing reports, including automated reports, reviews and dashboard panels.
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

## Components

Use Tools/reporting/report.py and report.css. The dashboard's .dash-section, .dash-table and
.dash-pill are canonical. Use deny (red) for blocking or P1, drift (orange) for deviation,
ask (amber) for pending decisions or P2, ok (green) for verified success, neutral for types
and P3. Always include the source label. Avoid relying on color, shape or hover alone.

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

## Verification

Compare totals, ranks, labels and links with source records and Markdown. Check collapsed blockers,
Tab, Enter, Space, return navigation, disabled scripts, offline loading, phone width and monochrome
print. Aim to identify outcome, top problem and next action in five seconds.
