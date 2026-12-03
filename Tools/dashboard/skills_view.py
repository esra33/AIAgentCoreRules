"""Tab 3: Skills & commands.

Cross-references three sources that should agree on "what commands exist": the Skills/*/SKILL.md
directories, MetaRouter.md's commands: block (reusing processes_view's YAML-block extraction),
and Documentation/08_Commands.md's hand-maintained pipe tables. Flags any command present in one
source but missing from another.
"""
import html
import re
from pathlib import Path

import processes_view

FRONTMATTER_FIELD_RE = re.compile(r'^(\w[\w-]*):\s*(.*)$')
DOC_COMMAND_ROW_RE = re.compile(r'\|\s*`(/\S[^`]*)`\s*\|')
BASE_NAME_RE = re.compile(r'^/([a-zA-Z0-9_-]+)')


def parse_frontmatter(text):
    if not text.startswith('---'):
        return {}
    end = text.find('\n---', 3)
    if end == -1:
        return {}
    fields = {}
    for line in text[3:end].splitlines():
        match = FRONTMATTER_FIELD_RE.match(line.strip())
        if match:
            fields[match.group(1)] = match.group(2).strip().strip('"')
    return fields


def skill_dirs(repo_root):
    return sorted(p for p in (repo_root / 'Skills').iterdir() if p.is_dir() and (p / 'SKILL.md').is_file())


def base_name(command):
    match = BASE_NAME_RE.match(command.strip())
    return match.group(1) if match else command.strip()


def documented_commands(repo_root):
    doc_path = repo_root / 'Documentation' / '08_Commands.md'
    if not doc_path.is_file():
        return set()
    return {base_name(m) for m in DOC_COMMAND_ROW_RE.findall(doc_path.read_text())}


def render_html(repo_root):
    dirs = skill_dirs(repo_root)
    skills = []
    for directory in dirs:
        fields = parse_frontmatter((directory / 'SKILL.md').read_text())
        skills.append({
            'dir': directory.name,
            'name': fields.get('name', directory.name),
            'description': fields.get('description', ''),
            'argument_hint': fields.get('argument-hint', ''),
        })

    meta_router = repo_root / 'Rules' / 'MetaRouter.md'
    blocks = processes_view.yaml_blocks(meta_router.read_text()) if meta_router.is_file() else []
    commands = processes_view.parse_commands(processes_view.find_block(blocks, 'commands') or '')

    skill_names = {s['name'] for s in skills}
    router_names = {base_name(c) for c in commands}
    doc_names = documented_commands(repo_root)
    all_names = skill_names | router_names | doc_names

    rows = []
    for skill in skills:
        rows.append(
            '<tr><td><code>/' + html.escape(skill['name']) + '</code></td><td>'
            + html.escape(skill['argument_hint']) + '</td><td>' + html.escape(skill['description']) + '</td></tr>'
        )
    skills_table = (
        '<table class="dash-table"><tr><th>Skill</th><th>Argument hint</th><th>Description</th></tr>'
        + ''.join(rows) + '</table>'
    )

    drift_rows = []
    for name in sorted(all_names):
        in_skills = name in skill_names
        in_router = name in router_names
        in_docs = name in doc_names
        if in_skills and in_router and in_docs:
            continue
        missing = []
        if not in_skills:
            missing.append('Skills/')
        if not in_router:
            missing.append('MetaRouter commands:')
        if not in_docs:
            missing.append('08_Commands.md')
        drift_rows.append(
            '<tr><td><code>/' + html.escape(name) + '</code></td><td><span class="dash-pill drift">missing from '
            + html.escape(', '.join(missing)) + '</span></td></tr>'
        )
    drift_section = ''
    if drift_rows:
        drift_section = (
            '<div class="dash-section"><h2>Drift (' + str(len(drift_rows)) + ')</h2>'
            '<table class="dash-table"><tr><th>Command</th><th>Issue</th></tr>' + ''.join(drift_rows) + '</table></div>'
        )
    else:
        drift_section = '<div class="dash-section"><h2>Drift</h2><p>No drift between Skills/, MetaRouter commands:, and 08_Commands.md.</p></div>'

    return (
        '<div class="dash-section"><h2>Skills (' + str(len(skills)) + ')</h2>' + skills_table + '</div>'
        + drift_section
    )
