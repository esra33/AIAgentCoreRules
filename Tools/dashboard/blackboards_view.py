"""Tab: cross-session blackboards, aggregated across every registered project.

Reads <project>/GitIgnoreReports/Blackboards/*/ directly via Tools/blackboard/blackboard.py's
own list_blackboards/read_entries -- not a reimplementation of its JSONL parsing. Aggregates
across every project dashboard_projects.known_roots() returns, the same pattern sessions_view.py
uses for Sessions: the dashboard itself is framework-rooted (repo_root is always the
AIAgentCoreRules checkout), but blackboards are host-project-owned data, written under whichever
project a chunk's session was actually in.

Capped to MAX_BOARDS / MAX_ENTRIES_PER_BOARD so this tab's per-poll rebuild (dashboard_server.py
rebuilds every SECTIONS module's render_html() on each 1s poll) stays cheap as blackboard history
grows -- the same discipline sessions_view.py's MAX_SESSIONS already pays for.
"""
import html
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'blackboard'))
import blackboard  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dashboard_projects  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'reporting'))
from report import badge  # noqa: E402

MAX_BOARDS = 50
MAX_ENTRIES_PER_BOARD = 20


def status_badge(status):
    tones = {'open': 'ok', 'closed': ''}
    return badge(status, tones.get(str(status).lower(), ''))


def project_boards(repo_root):
    """[(project_root, board_meta), ...] across every registered project, newest activity first."""
    boards = []
    for root in dashboard_projects.known_roots(repo_root):
        try:
            project_meta = blackboard.list_blackboards(project=root)
        except (OSError, ValueError):
            continue
        for meta in project_meta:
            boards.append((root, meta))
    boards.sort(key=lambda pair: pair[1].get('last_activity') or '', reverse=True)
    return boards


def render_html(repo_root):
    all_boards = project_boards(repo_root)
    shown = all_boards[:MAX_BOARDS]

    sections = []
    for root, meta in shown:
        board_id = meta.get('id', '')
        entries = []
        try:
            entries = blackboard.read_entries(board_id, limit=MAX_ENTRIES_PER_BOARD, project=root)
        except (OSError, ValueError):
            pass
        entry_rows = ''.join(
            '<tr><td>' + html.escape(str(entry.get('time', ''))) + '</td><td>'
            + html.escape(str(entry.get('chunk', ''))) + '</td><td>'
            + badge(entry.get('kind')) + '</td><td>'
            + html.escape(str(entry.get('text', ''))) + '</td></tr>'
            for entry in entries
        )
        entries_table = (
            '<table class="dash-table"><tr><th>Time</th><th>Chunk</th><th>Kind</th><th>Text</th></tr>'
            + entry_rows + '</table>' if entries else '<p>No entries yet.</p>'
        )
        sections.append(
            '<div class="dash-section"><h3>' + html.escape(Path(root).name) + ' / '
            + html.escape(board_id) + ' ' + status_badge(meta.get('status')) + '</h3><p>'
            + html.escape(meta.get('description', '')) + ' — created by '
            + html.escape(str(meta.get('created_by', ''))) + ', '
            + str(meta.get('entry_count', 0)) + ' entries</p>' + entries_table + '</div>'
        )

    shown_note = (
        f' (showing {len(shown)} most recent of {len(all_boards)})'
        if len(all_boards) > len(shown) else ''
    )
    body = ''.join(sections) if sections else '<p>No blackboards recorded yet.</p>'
    return '<div class="dash-section"><h2>Blackboards' + shown_note + '</h2></div>' + body
