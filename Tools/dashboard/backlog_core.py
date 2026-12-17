"""Stdlib-only Backlog/*.md file-format logic: parsing, creation, and status transitions.

No rendering, no cross-module imports beyond the standard library -- this is the part of the
mechanism a caller outside this repo can copy wholesale (see scaffold_backlog.py) without pulling
in this Dashboard's own HTML rendering."""
import re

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
