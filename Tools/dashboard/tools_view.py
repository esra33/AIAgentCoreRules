"""Tab 5: Tools CLI manual.

Lists every Tools/by-domain/*/README.md entry plus command_catalog.py's routed methods not
already covered by a by-domain entry. Each tool's --help output is fetched lazily by the client
(GET /api/tool-help?tool=<name>, triggered by a click in static/review_ui.js) rather than run
eagerly for every tool on every page load.
"""
import html
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

DOMAIN_ENTRY_RE = re.compile(r'^-\s*\[([^\]]+)\]\(([^)]+)\):\s*(.*)$')
TOOL_NAME_RE = re.compile(r'^[a-zA-Z0-9_-]+$')


def load_command_catalog(repo_root):
    # Loaded by exact file path (not sys.path + import) so repeated calls with a different
    # repo_root (the test suite) never risk returning another root's cached sys.modules entry.
    path = repo_root / 'Tools' / 'command_catalog.py'
    if not path.is_file():
        return None
    spec = importlib.util.spec_from_file_location('dashboard_tools_view_command_catalog', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def domain_entries(repo_root):
    entries = []
    by_domain = repo_root / 'Tools' / 'by-domain'
    if not by_domain.is_dir():
        return entries
    for domain_dir in sorted(p for p in by_domain.iterdir() if p.is_dir()):
        readme = domain_dir / 'README.md'
        if not readme.is_file():
            continue
        for line in readme.read_text().splitlines():
            match = DOMAIN_ENTRY_RE.match(line.strip())
            if match:
                entries.append({'domain': domain_dir.name, 'tool': match.group(1), 'description': match.group(3)})
    return entries


def routed_tools(repo_root):
    catalog = load_command_catalog(repo_root)
    if catalog is None:
        return {}
    return {row[1]: {'category': row[0], 'runner': row[2], 'target': row[3],
                     'signature': row[4], 'purpose': row[5]} for row in catalog.ROUTES}


def tool_entry_script(repo_root, tool):
    routed = routed_tools(repo_root)
    if tool in routed:
        return repo_root / 'Tools' / routed[tool]['target'], routed[tool]['runner']
    tool_dir = repo_root / 'Tools' / tool
    if not tool_dir.is_dir():
        raise ValueError(f'Unknown tool: {tool}')
    underscored = tool_dir / (tool.replace('-', '_') + '.py')
    if underscored.is_file():
        return underscored, 'python'
    for candidate in sorted(tool_dir.glob('*.py')):
        if 'argparse' in candidate.read_text(errors='ignore'):
            return candidate, 'python'
    raise ValueError(f'No CLI entry point found for: {tool}')


def tool_help(repo_root, tool):
    if not tool or not TOOL_NAME_RE.match(tool):
        raise ValueError('Invalid tool name')
    script, runner = tool_entry_script(repo_root, tool)
    if not script.is_file():
        raise ValueError(f'Entry point not found: {script}')
    command = ['bash', str(script), '-h'] if runner == 'bash' else [sys.executable, str(script), '-h']
    result = subprocess.run(command, cwd=repo_root, capture_output=True, text=True, timeout=10)
    return (result.stdout or result.stderr or '(no output)').strip()


def _help_button(repo_root, tool):
    return (
        '<button class="tool-help-btn" data-tool="' + html.escape(tool) + '">--help</button>'
        '<pre class="dash-tool-help" id="tool-help-' + html.escape(tool) + '"></pre>'
    )


def render_html(repo_root):
    routed = routed_tools(repo_root)
    domains = domain_entries(repo_root)

    rows = []
    seen = set()
    for entry in domains:
        tool = entry['tool']
        seen.add(tool)
        domain = entry['domain']
        purpose = entry['description']
        rows.append(
            '<tr><td>' + html.escape(tool) + '</td><td>' + html.escape(domain) + '</td><td>'
            + html.escape(purpose) + '</td><td>' + _help_button(repo_root, tool) + '</td></tr>'
        )
    for tool, info in routed.items():
        if tool in seen:
            continue
        rows.append(
            '<tr><td>' + html.escape(tool) + '</td><td>' + html.escape(info['category']) + '</td><td>'
            + html.escape(info['purpose']) + '</td><td>' + _help_button(repo_root, tool) + '</td></tr>'
        )

    table = (
        '<table class="dash-table"><tr><th>Tool</th><th>Domain / category</th><th>Purpose</th><th>Manual</th></tr>'
        + ''.join(rows) + '</table>'
    )
    return '<div class="dash-section"><h2>Tools (' + str(len(rows)) + ')</h2>' + table + '</div>'
