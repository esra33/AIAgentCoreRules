"""List the framework backlog and render individual Markdown items."""
import html
import re
from urllib.parse import urlencode

import retro_page

ITEM_NAME = re.compile(r'\d+_[\w-]+\.md', re.ASCII)
METADATA = re.compile(r'^- \*\*(Priority|Effort|Lane|Status):\*\* (.+)$', re.MULTILINE)
STATUS_LINE = re.compile(r'^- \*\*Status:\*\* .+$', re.MULTILINE)
SKIPPED = re.compile(r'^skipped\b', re.I)
SLUG_INVALID = re.compile(r'[^a-z0-9]+')
NUMBER_PREFIX = re.compile(r'(\d+)_')

PRIORITIES = ('High', 'Medium', 'Low')
EFFORTS = ('Small', 'Medium', 'Large')
LANES = ('small_task', 'large_task', 'bug_fix', 'investigation', 'feature', 'other')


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


def _slugify(title):
    slug = SLUG_INVALID.sub('-', title.lower()).strip('-')[:50].strip('-')
    return slug or 'item'


def _next_number(repo_root):
    directory = repo_root / 'Backlog'
    numbers = [int(match.group(1)) for path in directory.glob('*.md')
               if (match := NUMBER_PREFIX.match(path.name))]
    return max(numbers, default=0) + 1


def create_item(repo_root, title, description, priority, effort, lane):
    """Writes a new minimal Backlog/NNNN_slug.md (Status: Open, raw description under Problem)
    and returns it via read_item(). Mirrors the hand-written items' metadata-line format so the
    list/detail views need no special-casing for one created through the dashboard."""
    title = title.strip() if isinstance(title, str) else ''
    description = description.strip() if isinstance(description, str) else ''
    if not title:
        raise ValueError("A title is required.")
    if not description:
        raise ValueError("A description is required.")
    if priority not in PRIORITIES:
        raise ValueError("Unknown priority.")
    if effort not in EFFORTS:
        raise ValueError("Unknown effort.")
    if lane not in LANES:
        raise ValueError("Unknown lane.")
    directory = repo_root / 'Backlog'
    filename = f"{_next_number(repo_root):04d}_{_slugify(title)}.md"
    path = directory / filename
    if path.exists():
        raise ValueError("A backlog item with that name already exists.")
    path.write_text(
        f"# {title}\n\n"
        f"- **Priority:** {priority}\n"
        f"- **Effort:** {effort}\n"
        f"- **Lane:** {lane}\n"
        f"- **Status:** Open\n\n"
        f"## Problem\n{description}\n",
        encoding='utf-8',
    )
    return read_item(repo_root, filename)


def _rewrite_status(source, new_status):
    header, sep, body = source.partition('\n## ')
    if STATUS_LINE.search(header):
        header = STATUS_LINE.sub(f'- **Status:** {new_status}', header, count=1)
    else:
        header = header.rstrip('\n') + f'\n- **Status:** {new_status}\n'
    return header + (sep + body if sep else '')


def disregard_item(repo_root, filename):
    """Marks an open item Skipped in place -- non-destructive, reusing the 'skipped' closed
    status this module already recognizes, so the item shows as closed instead of disappearing."""
    item = read_item(repo_root, filename)
    if item['closed']:
        raise ValueError("This item is already closed.")
    path = repo_root / 'Backlog' / filename
    path.write_text(_rewrite_status(item['source'], 'Skipped'), encoding='utf-8')
    return read_item(repo_root, filename)


def remove_item(repo_root, filename):
    """Permanently deletes a backlog file -- only once it has already been disregarded (Skipped),
    so a single click can't destroy an item that was never reviewed first."""
    item = read_item(repo_root, filename)
    if not SKIPPED.match(item['status']):
        raise ValueError("Only a disregarded (skipped) item can be removed.")
    (repo_root / 'Backlog' / filename).unlink()
    return {'filename': filename}


ADD_DIALOG = """
<button type="button" id="open-backlog-add">+ New backlog item</button>
<dialog id="backlog-add" aria-labelledby="backlog-add-title">
  <h2 id="backlog-add-title">New backlog item</h2>
  <form>
    <label>Title <input name="title" maxlength="120" required></label>
    <label>Description <textarea name="description" rows="4" maxlength="4000" required></textarea></label>
    <label>Priority
      <select name="priority">
        <option>High</option><option selected>Medium</option><option>Low</option>
      </select>
    </label>
    <label>Effort
      <select name="effort">
        <option>Small</option><option selected>Medium</option><option>Large</option>
      </select>
    </label>
    <label>Lane
      <select name="lane">
        <option value="small_task">small_task</option>
        <option value="large_task">large_task</option>
        <option value="bug_fix">bug_fix</option>
        <option value="investigation">investigation</option>
        <option value="feature">feature</option>
        <option value="other">other</option>
      </select>
    </label>
    <p role="status"></p>
    <button type="button" data-close>Cancel</button>
    <button type="submit" data-action="submit">Submit</button>
    <button type="submit" data-action="compliment">Compliment Using AI</button>
  </form>
</dialog>
"""


def _sort_header(label, key, rank_order=None):
    """A <th> whose text is a data-sort-key button, picked up by review_ui.js's generic
    initSortableFilterableTable() -- rank_order (e.g. PRIORITIES) makes that column sort by
    High/Medium/Low rather than alphabetically; omitted it falls back to a plain string sort."""
    order_attr = f' data-sort-order="{",".join(rank_order)}"' if rank_order else ''
    return f'<th><button type="button" class="dash-sort" data-sort-key="{key}"{order_attr}>{label}</button></th>'


def _toolbar_html():
    """Text + per-column filters over the table's own row data-* attributes, and a Reset button
    -- also read generically by initSortableFilterableTable() via data-table-toolbar/
    data-filter-text/data-filter-field/data-table-reset, with no backlog-specific JS of its own."""
    priority_options = ''.join(f'<option value="{p}">{p}</option>' for p in PRIORITIES)
    effort_options = ''.join(f'<option value="{e}">{e}</option>' for e in EFFORTS)
    lane_options = ''.join(f'<option value="{lane}">{lane}</option>' for lane in LANES)
    return (
        '<div class="dash-toolbar rg-toolbar" data-table-toolbar="backlog">'
        '<input type="search" class="rg-search" data-filter-text="title" placeholder="Filter by title...">'
        f'<select class="dash-select" data-filter-field="priority"><option value="">All priorities</option>{priority_options}</select>'
        f'<select class="dash-select" data-filter-field="effort"><option value="">All efforts</option>{effort_options}</select>'
        f'<select class="dash-select" data-filter-field="lane"><option value="">All lanes</option>{lane_options}</select>'
        '<select class="dash-select" data-filter-field="status"><option value="">All statuses</option>'
        '<option value="open">Open</option><option value="closed">Closed</option></select>'
        '<button type="button" class="rg-panel-toggle" data-table-reset="backlog">Reset</button>'
        '</div>'
    )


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
        effort = html.escape(item['metadata'].get('Effort', ''))
        lane = html.escape(item['metadata'].get('Lane', ''))
        status = html.escape(item['status'].split(' — ', 1)[0])
        closed_value = 'closed' if item['closed'] else 'open'
        pill = 'ok' if item['closed'] else 'ask'
        rows.append(
            f'<tr class="retro-row backlog-row{active}" data-title="{title}" data-priority="{priority}" '
            f'data-effort="{effort}" data-lane="{lane}" data-status="{closed_value}">'
            f'<td><button type="button" class="backlog-inspect" data-url="{url}">{title}</button></td>'
            f'<td>{priority}</td><td>{effort}</td><td>{lane}</td>'
            f'<td><span class="dash-pill {pill}">{status}</span></td>'
            f'<td><a href="{url}" target="_blank" rel="noopener" aria-label="Open {title} in a new tab">Open</a></td></tr>'
        )
    if not rows:
        return f'<div class="dash-section"><h2>Backlog</h2>{ADD_DIALOG}<p>No backlog items found.</p></div>'
    headers = (
        _sort_header('Item', 'title')
        + _sort_header('Priority', 'priority', PRIORITIES)
        + _sort_header('Effort', 'effort', EFFORTS)
        + _sort_header('Lane', 'lane')
        + _sort_header('Status', 'status')
        + '<th>New tab</th>'
    )
    return (
        '<div class="dash-section">'
        f'<h2 data-table-count="backlog" data-count-label="Backlog">Backlog ({len(rows)})</h2>'
        f'{ADD_DIALOG}{_toolbar_html()}'
        '<div class="retro-cols"><div class="retro-list-wrap">'
        f'<table class="dash-table" data-table="backlog"><thead><tr>{headers}</tr></thead>'
        '<tbody>' + ''.join(rows) + '</tbody></table></div>'
        f'<aside class="retro-panel"><iframe id="backlog-frame" title="Backlog item" src="{first_url}">'
        '</iframe></aside></div></div>'
    )


def render_detail(item):
    title = html.escape(item['title'])
    filename = html.escape(item['filename'], quote=True)
    if SKIPPED.match(item['status']):
        action = (
            '<p>This item was disregarded.</p>'
            f'<button type="button" id="remove-backlog" data-item="{filename}">Remove</button>'
            '<p id="backlog-action-status" role="status"></p>'
        )
    elif item['closed']:
        action = '<p>This item is closed.</p>'
    else:
        action = (
            f'<button type="button" id="implement-backlog" data-item="{filename}">Implement</button>'
            f'<button type="button" id="disregard-backlog" data-item="{filename}">Disregard</button>'
            '<p id="backlog-launch-status" role="status"></p>'
            '<p id="backlog-action-status" role="status"></p>'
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
