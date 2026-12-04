"""Tab: Retros.

One selectable row per session that has a retro.md, newest first -- reuses sessions_view's own
directory listing and session.json loader rather than re-deriving them. The status pill comes
from retro_page.statuses(): green ("done") when every proposal is applied or skipped (or there
are none), yellow ("pending") when at least one is still open. Selecting a row opens that
session's retro.html, server-rendered through dashboard_server's own /retro route so the page's
Implement buttons can call back into this same server (see agent_launch.py).
"""
import html
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sessions_view  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'session-lifecycle'))
import retro_page  # noqa: E402


def retro_rows(repo_root):
    """[{folder, title, pending, total}] for every session with a retro.md, newest first."""
    rows = []
    for path in sessions_view.session_dirs(repo_root)[:sessions_view.MAX_SESSIONS]:
        retro_path = path / 'retro.md'
        if not retro_path.is_file():
            continue
        session = sessions_view.load_session(path) or {}
        try:
            items = retro_page.statuses(retro_path.read_text(errors="replace"))
        except OSError:
            continue
        pending = sum(1 for item in items if item["status"] == "pending")
        rows.append({
            "folder": path.name,
            "title": session.get("title") or path.name,
            "pending": pending,
            "total": len(items),
        })
    return rows


def render_html(repo_root):
    rows = retro_rows(repo_root)
    if not rows:
        return '<div class="dash-section"><h2>Retros</h2><p>No retros recorded yet.</p></div>'

    table_rows = []
    for row in rows:
        pill = ('<span class="dash-pill ask">%d pending</span>' % row["pending"] if row["pending"]
                else '<span class="dash-pill ok">done</span>')
        table_rows.append(
            '<tr><td>%s</td><td><a href="/retro?folder=%s" target="_blank">%s</a></td><td>%d</td></tr>'
            % (pill, html.escape(row["folder"], quote=True), html.escape(row["title"]), row["total"])
        )
    table = (
        '<table class="dash-table"><tr><th>Status</th><th>Retro</th><th>Proposals</th></tr>'
        + ''.join(table_rows) + '</table>'
    )
    return '<div class="dash-section"><h2>Retros (%d)</h2>%s</div>' % (len(rows), table)
