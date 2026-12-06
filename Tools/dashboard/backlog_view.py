"""List the framework backlog and render individual Markdown items."""
import html
import re
from urllib.parse import urlencode

import retro_page

ITEM_NAME = re.compile(r'\d+_[\w-]+\.md', re.ASCII)
METADATA = re.compile(r'^- \*\*(Priority|Effort|Lane|Status):\*\* (.+)$', re.MULTILINE)


def read_item(repo_root, filename):
    if not isinstance(filename, str) or not ITEM_NAME.fullmatch(filename):
        raise ValueError("Unknown backlog item.")
    directory = repo_root / 'Backlog'
    path = directory / filename
    if path.resolve() != repo_root.resolve() / 'Backlog' / filename or not path.is_file():
        raise ValueError("Unknown backlog item.")
    source = path.read_text(encoding='utf-8', errors='replace')
    first_line = source.partition('\n')[0]
    metadata = dict(METADATA.findall(source.split('\n## ', 1)[0]))
    status = metadata.get('Status', 'Open')
    closed = bool(re.match(r'^(resolved|completed|done|closed|implemented|skipped)\b', status, re.I))
    return {
        'filename': filename,
        'title': first_line.removeprefix('# ').strip() if first_line.startswith('# ') else path.stem,
        'source': source,
        'metadata': metadata,
        'status': status,
        'closed': closed,
    }


def item_url(filename):
    return '/backlog?' + urlencode({'item': filename})


def render_html(repo_root):
    rows = []
    first_url = None
    for path in sorted((repo_root / 'Backlog').glob('*.md')):
        try:
            item = read_item(repo_root, path.name)
        except (ValueError, FileNotFoundError):
            continue
        url = html.escape(item_url(path.name), quote=True)
        active = ' active' if first_url is None else ''
        if first_url is None:
            first_url = url
        title = html.escape(item['title'])
        priority = html.escape(item['metadata'].get('Priority', ''))
        status = html.escape(item['status'].split(' — ', 1)[0])
        pill = 'ok' if item['closed'] else 'ask'
        rows.append(
            f'<tr class="retro-row backlog-row{active}">'
            f'<td><button type="button" class="backlog-inspect" data-url="{url}">{title}</button></td>'
            f'<td>{priority}</td><td><span class="dash-pill {pill}">{status}</span></td>'
            f'<td><a href="{url}" target="_blank" rel="noopener" aria-label="Open {title} in a new tab">Open</a></td></tr>'
        )
    if not rows:
        return '<div class="dash-section"><h2>Backlog</h2><p>No backlog items found.</p></div>'
    return (
        f'<div class="dash-section"><h2>Backlog ({len(rows)})</h2>'
        '<div class="retro-cols"><div class="retro-list-wrap">'
        '<table class="dash-table"><thead><tr><th>Item</th><th>Priority</th><th>Status</th>'
        '<th>New tab</th></tr></thead><tbody>' + ''.join(rows) + '</tbody></table></div>'
        f'<aside class="retro-panel"><iframe id="backlog-frame" title="Backlog item" src="{first_url}">'
        '</iframe></aside></div></div>'
    )


def render_detail(item):
    title = html.escape(item['title'])
    filename = html.escape(item['filename'], quote=True)
    action = '<p>This item is closed.</p>' if item['closed'] else (
        f'<button type="button" id="implement-backlog" data-item="{filename}">Implement</button>'
        '<p id="backlog-launch-status" role="status"></p>'
    )
    body = retro_page.blocks(item['source'], heading_ids=True)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'">
<title>{title}</title>
<link rel="stylesheet" href="/static/review_ui.css">
<script defer src="/static/review_ui.js"></script>
</head>
<body class="backlog-detail"><main>{action}{body}</main></body>
</html>"""
