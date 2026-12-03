"""Tab 1: Rules & tags.

Parses Rules/*.md's '## apply:' header (always vs on-demand, and who loads it), CoreTags.md's
tag-definition table (the same row pattern Tools/tag-candidates/tag_candidates.py already uses),
and a per-file tag-usage cross-reference built from a plain [TAG] regex over the other rule files.
"""
import html
import re
from pathlib import Path

APPLY_HEADER_RE = re.compile(r'^##\s*apply:\s*(.+)$', re.MULTILINE)
TAG_TABLE_ROW_RE = re.compile(r'^\|\s*\*\*\[([A-Z0-9_]+)\]\*\*\s*\|\s*(.*?)\s*\|\s*$')
TAG_USAGE_RE = re.compile(r'\[([A-Z0-9_]{2,15})\]')


def rule_files(repo_root):
    return sorted((repo_root / 'Rules').glob('*.md'))


def parse_apply_header(text):
    match = APPLY_HEADER_RE.search(text)
    if not match:
        return 'unknown', ''
    header = match.group(1).strip()
    if header.startswith('always'):
        return 'always', ''
    prefix = 'on-demand — loaded by '
    if header.startswith(prefix):
        return 'on-demand', header[len(prefix):]
    return 'on-demand', header


def parse_core_tags(core_tags_path):
    tags = {}
    for line in core_tags_path.read_text().splitlines():
        match = TAG_TABLE_ROW_RE.match(line.strip())
        if match:
            tags[match.group(1)] = match.group(2)
    return tags


def tag_usage(repo_root, tags):
    usage = {tag: {} for tag in tags}
    for path in rule_files(repo_root):
        if path.name == 'CoreTags.md':
            continue
        counts = {}
        for match in TAG_USAGE_RE.finditer(path.read_text()):
            tag = match.group(1)
            if tag in tags:
                counts[tag] = counts.get(tag, 0) + 1
        for tag, count in counts.items():
            usage[tag][path.name] = count
    return usage


def render_html(repo_root):
    files = rule_files(repo_root)
    core_tags_path = repo_root / 'Rules' / 'CoreTags.md'
    tags = parse_core_tags(core_tags_path) if core_tags_path.is_file() else {}
    usage = tag_usage(repo_root, tags)

    rows = []
    for path in files:
        classification, loaded_by = parse_apply_header(path.read_text())
        pill = 'always' if classification == 'always' else html.escape(loaded_by or 'on-demand')
        rows.append(
            '<tr><td>' + html.escape(path.name) + '</td><td><span class="dash-pill">'
            + pill + '</span></td></tr>'
        )
    files_table = (
        '<table class="dash-table"><tr><th>Rule file</th><th>Applies</th></tr>'
        + ''.join(rows) + '</table>'
    )

    tag_rows = []
    for tag in sorted(tags):
        files_used = usage.get(tag, {})
        used_text = ', '.join(f'{name} ×{count}' for name, count in sorted(files_used.items())) or '—'
        tag_rows.append(
            '<tr><td><strong>[' + html.escape(tag) + ']</strong></td><td>' + html.escape(tags[tag])
            + '</td><td>' + used_text + '</td></tr>'
        )
    tags_table = (
        '<table class="dash-table"><tr><th>Tag</th><th>Definition</th><th>Used in</th></tr>'
        + ''.join(tag_rows) + '</table>'
    )

    return (
        '<div class="dash-section"><h2>Rule files (' + str(len(files)) + ')</h2>' + files_table + '</div>'
        + '<div class="dash-section"><h2>Core tags (' + str(len(tags)) + ')</h2>' + tags_table + '</div>'
    )
