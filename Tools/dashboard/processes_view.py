"""Tab 2: Processes & routing.

MetaRouter.md's mode_fork/routing/commands blocks are plain, flat-ish YAML embedded in fenced
```yaml blocks. PyYAML isn't available in this environment, so these are extracted with
targeted line-based parsing instead of a generic parser -- simple enough for this file's actual
shape (flat key: "quoted string" / [bracket, list] values), fragile only if that shape grows
real nesting or multi-line scalars.
"""
import html
import re
from pathlib import Path

YAML_FENCE_RE = re.compile(r'```yaml\n(.*?)\n```', re.DOTALL)
MODE_KEY_RE = re.compile(r'^  (\w+):\s*$')
FIELD_RE = re.compile(r'^    (\w+):\s*(.*)$')
ROUTING_ROW_RE = re.compile(r'^  ([\w]+):\s*(\[[^\]]*\])')
COMMAND_ROW_RE = re.compile(r'^  (/\S.*?):\s*"(.*)"\s*$')


def yaml_blocks(text):
    return YAML_FENCE_RE.findall(text)


def find_block(blocks, top_key):
    for block in blocks:
        lines = block.splitlines()
        if lines and lines[0].strip().startswith(top_key + ':'):
            return block
    return None


def parse_mode_fork(block):
    modes = {}
    current = None
    for line in block.splitlines()[1:]:
        mode_match = MODE_KEY_RE.match(line)
        if mode_match:
            current = mode_match.group(1)
            modes[current] = {}
            continue
        field_match = FIELD_RE.match(line)
        if field_match and current:
            modes[current][field_match.group(1)] = field_match.group(2).strip().strip('"')
    return modes


def parse_routing(block):
    routes = {}
    for line in block.splitlines()[1:]:
        match = ROUTING_ROW_RE.match(line)
        if match:
            paths = [p.strip() for p in match.group(2).strip('[]').split(',') if p.strip()]
            routes[match.group(1)] = paths
    return routes


def parse_commands(block):
    commands = {}
    for line in block.splitlines()[1:]:
        match = COMMAND_ROW_RE.match(line)
        if match:
            commands[match.group(1)] = match.group(2)
    return commands


def render_html(repo_root):
    meta_router = repo_root / 'Rules' / 'MetaRouter.md'
    blocks = yaml_blocks(meta_router.read_text()) if meta_router.is_file() else []
    mode_fork = parse_mode_fork(find_block(blocks, 'mode_fork') or '')
    routing = parse_routing(find_block(blocks, 'routing') or '')
    commands = parse_commands(find_block(blocks, 'commands') or '')

    mode_rows = []
    for mode, fields in mode_fork.items():
        mode_rows.append(
            '<tr><td><strong>' + html.escape(mode) + '</strong></td><td>'
            + html.escape(fields.get('looks_like', '')) + '</td><td>'
            + html.escape(fields.get('output', '')) + '</td><td>'
            + html.escape(fields.get('load', '')) + '</td></tr>'
        )
    mode_table = (
        '<table class="dash-table"><tr><th>Mode</th><th>Looks like</th><th>Output</th><th>Loads</th></tr>'
        + ''.join(mode_rows) + '</table>'
    )

    routing_rows = []
    for trigger, paths in sorted(routing.items()):
        routing_rows.append(
            '<tr><td>' + html.escape(trigger) + '</td><td>' + html.escape(', '.join(paths)) + '</td></tr>'
        )
    routing_table = (
        '<table class="dash-table"><tr><th>Trigger</th><th>Loads</th></tr>' + ''.join(routing_rows) + '</table>'
    )

    process_files = sorted((repo_root / 'Processes').glob('*.md'))
    process_rows = []
    for path in process_files:
        count = len(yaml_blocks(path.read_text()))
        process_rows.append(
            '<tr><td>' + html.escape(path.name) + '</td><td>' + str(count) + '</td></tr>'
        )
    process_table = (
        '<table class="dash-table"><tr><th>Process file</th><th>Embedded YAML blocks</th></tr>'
        + ''.join(process_rows) + '</table>'
    )

    command_rows = []
    for name, description in sorted(commands.items()):
        command_rows.append(
            '<tr><td><code>' + html.escape(name) + '</code></td><td>' + html.escape(description) + '</td></tr>'
        )
    command_table = (
        '<table class="dash-table"><tr><th>Command</th><th>Description</th></tr>'
        + ''.join(command_rows) + '</table>'
    )

    return (
        '<div class="dash-section"><h2>Mode classification (' + str(len(mode_fork)) + ')</h2>' + mode_table + '</div>'
        + '<div class="dash-section"><h2>Routing table (' + str(len(routing)) + ')</h2>' + routing_table + '</div>'
        + '<div class="dash-section"><h2>Process files</h2>' + process_table + '</div>'
        + '<div class="dash-section"><h2>Commands (' + str(len(commands)) + ')</h2>' + command_table + '</div>'
    )
