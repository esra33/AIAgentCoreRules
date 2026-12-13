"""Offline report components. Escape data before composing trusted HTML fragments."""
from html import escape
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent


def badge(label, tone=""):
    classes = "dash-pill" + (" " + escape(tone) if tone else "")
    return f'<span class="{classes}">{escape(str(label or "—"))}</span>'


def section(label, body, *, expanded=False):
    return ('<details class="dash-section"' + (' open' if expanded else '') +
            f'><summary>{label}</summary>{body}</details>')


def bar(label, value, maximum, records, estimated=False, context=""):
    width = max(0, min(100, 100 * value / maximum)) if maximum else 0
    style = "bar estimated" if estimated else "bar"
    caption = f'{escape(label)} · {value:,}' + (' est.' if estimated else '')
    if context:
        caption += f' <small title="{escape(context)}">{escape(context)}</small>'
    return section(f'{caption}<span class="{style}" style="width:{width:.2f}%"></span>', records)


def finding(priority, title, evidence, impact, fix):
    tone = {"P1": "deny", "P2": "ask", "Blocking": "deny", "Should-fix": "ask"}
    label = badge(priority, tone.get(priority, "")) + " " + escape(title)
    return section(label, f"<p>{evidence}</p><p>{escape(impact)}</p><p><strong>Next</strong> {escape(fix)}</p>")


def table(headers, rows):
    head = ''.join(f'<th scope="col">{cell}</th>' for cell in headers)
    body = ''.join('<tr>' + ''.join(f'<td>{cell}</td>' for cell in row) + '</tr>' for row in rows)
    return ('<div class="scroll" tabindex="0"><table class="dash-table">'
            f'<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>')


def page(title, overview, body):
    source = HERE.parent / 'dashboard/static/review_ui.css'
    dashboard = source.read_text() if source.exists() else ''
    palette = '\n'.join(line for line in dashboard.splitlines() if line.startswith('.dash-pill'))
    css = palette + (HERE / 'report.css').read_text()
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)}</title><style>{css}</style>
<body><main id="top"><h1>{escape(title)}</h1><header>{overview}</header>
<nav hidden><button>Expand all</button><button>Collapse all</button></nav>
{body}<a href="#top">Back to overview</a></main>
<script>
const controls = document.querySelector('nav');
controls.hidden = false;
controls.querySelectorAll('button').forEach((button,i) => {{
  button.onclick = () => document.querySelectorAll('details').forEach(d => d.open = i === 0);
}});
</script></body></html>"""


def inline(value):
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escape(value))
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", text)


def metrics(lines):
    """Consume only the headings, lists and tables emitted by session_lifecycle."""
    groups = []
    rows = []

    def flush():
        if rows:
            groups[-1][1].append(table(rows[0], rows[1:]))
            rows.clear()

    for line in lines:
        if line.startswith('| ') and line.endswith(' |'):
            if not re.fullmatch(r'[ |:-]+', line):
                rows.append([inline(cell.strip()) for cell in line[2:-2].split(' | ')])
            continue
        flush()
        if line.startswith('#'):
            groups.append((escape(line.lstrip('# ')), []))
        elif line:
            groups[-1][1].append('<p>' + inline(line.removeprefix('> ')) + '</p>')
    flush()
    _, intro = groups[0]
    fields = intro.pop()
    summary = intro.pop(0) if intro else 'Session details'
    overview = summary + ''.join(intro)
    body = section('Session details · ' + summary.removeprefix('<p>').removesuffix('</p>'), fields)
    for heading, parts in groups[1:]:
        body += section(heading, ''.join(parts))
    return page(lines[0][2:], overview, body)
