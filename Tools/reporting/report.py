"""Small, offline report components. Pass trusted HTML fragments only to composition APIs."""
from html import escape, unescape
from pathlib import Path
import math
import re
from statistics import median

HERE = Path(__file__).resolve().parent


class _HTML(str):
    """A fragment created by this module after its source text was escaped."""


def _text(value, *, unknown="Unknown"):
    if value is None or (isinstance(value, str) and not value.strip()):
        return unknown
    return str(value)


def badge(label, tone=""):
    label = escape(_text(label, unknown="—"))
    allowed = {"deny", "drift", "ask", "ok", "neutral"}
    tone = tone if tone in allowed else "neutral" if tone else ""
    classes = "dash-pill" + (" " + tone if tone else "")
    return _HTML(f'<span class="{classes}">{label}</span>')


def section(label, body, *, expanded=False, anchor=None):
    opened = " open" if expanded else ""
    # Composition arguments are HTML fragments; public source values should use badge/table.
    target = f' id="{escape(anchor)}"' if anchor else ""
    return _HTML(f'<details class="dash-section"{opened}><summary{target}>{label}</summary>{body}</details>')


def bar(label, value, maximum, records, estimated=False, context=""):
    valid = _number(value) and value >= 0
    valid_max = _number(maximum) and maximum > 0
    width = max(0, min(100, 100 * value / maximum)) if valid and valid_max else 0
    shown = f'{value:,}' if valid else "Unknown"
    status = "est." if estimated else "measured"
    caption = f'{escape(_text(label))} · {shown}'
    if valid:
        caption += f' <span class="bar-status">({status})</span>'
    if context:
        caption += f' <small>{escape(str(context))}</small>'
    style = "bar estimated" if estimated else "bar"
    visual = (f'<span aria-hidden="true" class="{style}" style="width:{width:.2f}%"></span>'
              if valid and valid_max else '')
    return section(caption + visual, records)


def finding(priority, title, evidence, impact, fix):
    tones = {"P1": "deny", "P2": "ask", "Blocking": "deny", "Should-fix": "ask",
             "P3": "neutral", "P4": "neutral"}
    label = badge(priority, tones.get(priority, "neutral")) + " " + escape(_text(title))
    body = (f'<p>{escape(_text(evidence))}</p><p>{escape(_text(impact))}</p>'
            f'<p><strong>Suggested next action:</strong> {escape(_text(fix))}</p>')
    return section(label, body)


def _cell(value):
    return str(value) if isinstance(value, _HTML) else escape(_text(value))


def table(headers, rows):
    head = ''.join(f'<th scope="col">{_cell(cell)}</th>' for cell in headers)
    body = ''.join('<tr>' + ''.join(f'<td>{_cell(cell)}</td>' for cell in row) + '</tr>' for row in rows)
    return _HTML('<div class="scroll" tabindex="0" role="region" aria-label="Report data table">'
                 f'<table class="dash-table"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>')


def page(title, overview, body):
    source = HERE.parent / 'dashboard/static/review_ui.css'
    dashboard = source.read_text(encoding="utf-8") if source.exists() else ''
    palette = '\n'.join(line for line in dashboard.splitlines() if line.startswith('.dash-pill'))
    css = palette + '\n' + (HERE / 'report.css').read_text(encoding="utf-8")
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(_text(title))}</title><style>{css}</style></head>
<body><main id="top"><h1>{escape(_text(title))}</h1><header id="overview">{overview}</header>
<nav aria-label="Report controls" hidden><button type="button">Expand all</button><button type="button">Collapse all</button></nav>
{body}<a href="#top">Back to overview</a></main>
<script>
const controls = document.querySelector('nav');
controls.hidden = false;
controls.querySelectorAll('button').forEach((button,i) => {{
  button.addEventListener('click', () => document.querySelectorAll('details').forEach(d => d.open = i === 0));
}});
</script></body></html>'''


def inline(value):
    """Escape plain Markdown text, then preserve its minimal inline emphasis/code syntax."""
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escape(_text(value)))
    return _HTML(re.sub(r"`([^`]+)`", r"<code>\1</code>", text))


def metrics(lines):
    """Render lifecycle Markdown to self-contained HTML; retain headings and source values.

    `lines` remains the session lifecycle integration contract. Missing fields are rendered as
    unknown text; this renderer does not infer a zero or a successful verdict.
    """
    lines = list(lines or [])
    if not lines:
        return page("Session report", '<p>No report data available.</p>', '')
    overview = []
    groups = []
    rows = []

    def flush():
        if rows and groups:
            groups[-1][1].append(table(rows[0], rows[1:]))
        rows.clear()

    for line in lines:
        if line.startswith('| ') and line.endswith(' |'):
            if not re.fullmatch(r'[ |:-]+', line):
                rows.append([inline(cell.strip()) for cell in line[2:-2].split(' | ')])
            continue
        flush()
        if line.startswith('> ') and len(groups) == 1:
            text = inline(unescape(line[2:]))
            style = ' class="warning"' if text.startswith("▲") else ""
            overview.append(f'<p{style}>{text}</p>')
        elif line.startswith('#'):
            heading = re.sub(r'^#+\s*', '', line)
            groups.append((heading, []))
        elif line.strip():
            if not groups:
                groups.append(("Session details", []))
            groups[-1][1].append(_HTML('<p>' + inline(unescape(line)) + '</p>'))
    flush()
    if not groups:
        return page("Session report", '<p>No report data available.</p>', '')
    title = groups[0][0] or "Session report"
    intro = groups[0][1]
    summary = ''.join(overview) or '<p>Session details</p>'
    body = section("Session details", ''.join(intro), anchor="session-details") if intro else ''
    empty = []
    anchors = {"session-details", "top", "overview"}
    for heading, parts in groups[1:]:
        if parts in (['<p>- none</p>'], ['<p>- none run</p>']):
            empty.append(escape(heading))
            continue
        base = re.sub(r"[^a-z0-9]+", "-", heading.lower()).strip("-") or "evidence"
        anchor = base
        suffix = 1
        while anchor in anchors:
            suffix += 1
            anchor = f"{base}-{suffix}"
        anchors.add(anchor)
        body += section(escape(heading), ''.join(parts), anchor=anchor)
    if empty:
        body += '<p class="empty"><strong>None recorded</strong> · ' + ' · '.join(empty) + '</p>'
    return page(title, summary, body)


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def histogram(label, observations, edges, unit=""):
    """Return explicit histogram bins and exact counts from raw observations."""
    values, bounds = list(observations or []), list(edges or [])
    if len(bounds) < 2 or any(not _number(v) for v in bounds) or bounds != sorted(set(bounds)):
        raise ValueError("edges must be strictly increasing finite numbers")
    valid = [v for v in values if _number(v)]
    counts = [sum(a <= v < b for v in valid) for a, b in zip(bounds, bounds[1:])]
    counts[-1] += sum(v == bounds[-1] for v in valid)
    outside = sum(v < bounds[0] or v > bounds[-1] for v in valid)
    rows = [(f'[{a:g}, {b:g}{"]" if i == len(counts)-1 else ")"} {unit}'.strip(), n)
            for i, (a, b, n) in enumerate(zip(bounds, bounds[1:], counts))]
    if outside:
        rows.append(("Outside stated bins", outside))
    heading = f'<h2>{escape(_text(label))}</h2>'
    if not valid:
        return _HTML(heading + '<p>No measured observations available.</p>')
    peak = max(counts)
    bars = ''.join(f'<span style="height:{100 * n / peak if peak else 0:.2f}%"></span>'
                   for n in counts)
    p90 = sorted(valid)[math.ceil(.9 * len(valid)) - 1]
    return _HTML(f'<section class="report-histogram">{heading}'
                 f'<p>{len(valid)} measured observations · {len(values) - len(valid)} missing · '
                 f'Median {median(valid):g} {escape(unit)} · P90 (nearest rank) {p90:g} {escape(unit)}</p>'
                 f'<div class="bins" aria-hidden="true">{bars}</div>'
                 + table(["Bin", "Count"], rows) + '</section>')


def heatmap(rows, threshold, unit=""):
    """Render labeled recurrence cells with exact values; color is supplementary."""
    if not _number(threshold):
        raise ValueError("threshold must be finite")
    records = list(rows or [])
    width = max((len(values) for _, values in records), default=0)
    rendered = []
    for label, values in records:
        measured = [v for v in values if _number(v)]
        frequency = f"{sum(v > threshold for v in measured)}/{len(measured)}" if measured else "Unknown"
        cells = [_text(label), frequency]
        for value in values:
            if value is None:
                cells.append(_HTML('<span class="heatmap-missing">Unknown</span>'))
            elif _number(value):
                state = "heatmap-high" if value > threshold else "heatmap-normal"
                cells.append(_HTML(f'<span class="{state}">{value:g} {escape(unit)}</span>'))
            else:
                cells.append("Unknown")
        cells.extend(["Unknown"] * (width - len(values)))
        rendered.append(cells)
    headers = ["Series", "Above threshold"] + [f"Run {i+1}" for i in range(width)]
    return _HTML(f'<section class="report-heatmap"><p>Threshold: &gt; {threshold:g} {escape(unit)}.</p>'
                 + str(table(headers, rendered)) + '</section>')


def trend(series, unit=""):
    """Render ordered series on a shared zero-based domain; None is a visible gap."""
    items = [(str(label), list(values)) for label, values in (series or [])]
    observed = [v for _, values in items for v in values if _number(v)]
    if not observed:
        return _HTML("<p>No measured trend available.</p>")
    low, high = min(0, min(observed)), max(0, max(observed))
    length = max(len(values) for _, values in items)
    rows = []
    for label, values in items:
        paths, points = [], []
        for i in range(length):
            value = values[i] if i < len(values) else None
            if _number(value):
                x = 4 + 152 * i / max(1, length - 1)
                y = 36 - 32 * (value - low) / (high - low or 1)
                points.append(f"{x:.1f},{y:.1f}")
                paths.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2" fill="currentColor"/>')
            elif points:
                paths.append(_segment(points))
                points = []
        if points:
            paths.append(_segment(points))
        svg = _HTML('<svg class="report-trend-chart" viewBox="0 0 160 40" aria-hidden="true">'
                    + ''.join(paths) + '</svg>')
        exact = [f'{v:g} {unit}' if _number(v) else "Unknown (gap)" for v in values]
        rows.append([label, svg, *exact, *(["Unknown (gap)"] * (length - len(values)))])
    headers = ["Series", "Trend"] + [f"Point {i+1}" for i in range(length)]
    return _HTML(f'<section class="report-trend"><p>Shared scale: {low:g}–{high:g} {escape(unit)}. '
                 'Missing observations remain gaps.</p>' + table(headers, rows) + '</section>')


def _segment(points):
    if len(points) < 2:
        return ""
    return f'<polyline points="{" ".join(points)}" stroke="currentColor" fill="none" stroke-width="2"/>'


def composition(total, parts, unit=""):
    """Show shares only when nonnegative parts reconcile exactly to the declared total."""
    items = [(str(label), value) for label, value in (parts or [])]
    valid = _number(total) and total >= 0 and all(_number(v) and v >= 0 for _, v in items)
    subtotal = sum(v for _, v in items if _number(v))
    reconciled = valid and total > 0 and subtotal == total
    rows = [[label, f'{value:,} {unit}' if _number(value) else "Unknown",
             f'{100 * value / total:g}%' if reconciled else "—"] for label, value in items]
    data = table(["Part", "Value", "Share"], rows)
    if not reconciled:
        if valid and subtotal != total:
            note = f'Discrepancy: {subtotal - total:+g} {escape(unit)}. Declared total {total:g}.'
        elif valid:
            note = "Total is zero. Percentages are undefined."
        else:
            note = "Total or parts unknown or invalid. Shares withheld."
        return _HTML(f'<section class="report-composition"><p>{note} Normalized composition graphic withheld.</p>{data}</section>')
    stack = ''.join(f'<span class="composition-segment" style="width:{v/total*100:.3f}%"></span>'
                    for _, v in items)
    return _HTML(f'<section class="report-composition"><p>Total: {total:g} {escape(unit)}.</p>'
                 f'<div class="composition-stack" aria-hidden="true">{stack}</div>{data}</section>')
