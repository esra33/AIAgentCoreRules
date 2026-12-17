"""Tab: Retros.

Master-detail: one selectable row per session that has a retro.md, newest first -- reuses
sessions_view's own directory listing and session.json loader rather than re-deriving them. The
status pill comes from retro_page.statuses(): green ("done") when every proposal is applied or
skipped (or there are none), yellow ("pending") when at least one is still open. Clicking a row
(delegated in static/review_ui.js, since a <script> embedded in this tab's own HTML string would
not run -- it's inserted via innerHTML) loads that session's retro.html inline into the
#retro-frame iframe, server-rendered through dashboard_server's own /retro route so the page's
Implement buttons can still call back into this same server (see agent_launch.py). The most
recent retro is preselected so the tab shows something without needing a click. The title link
still opens in a new tab, for anyone who wants that instead. A deep link
(?tab=Retros&folder=<name>, used when /end-session hands off to an already-running dashboard
instead of opening the bare file -- see session_lifecycle.py's retro_open_target()) preselects
that folder's row via the same review_ui.js wiring.
"""
import html
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sessions_view  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'session-lifecycle'))
import retro_page  # noqa: E402


def retro_rows(repo_root):
    """[{folder, title, project, pending, total}] for every session with a retro.md, newest
    first. project_label() names which registered project (or the framework checkout itself)
    each row came from -- session_dirs() now aggregates across all of them, see sessions_view."""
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
            "project": sessions_view.project_label(session),
            "pending": pending,
            "total": len(items),
        })
    return rows


COMPILE_BUTTON = (
    '<p><button type="button" onclick="compileMetaRetro(this)">Compile meta retro</button> '
    '<span class="copied" aria-live="polite"></span></p>'
)


def render_html(repo_root):
    rows = retro_rows(repo_root)

    # Check for meta-retro compile report
    meta_retro_path = Path(repo_root) / 'GitIgnoreReports' / 'MetaReviews' / '2026-12-15_MetaRetroCompile.md'
    has_meta_retro = meta_retro_path.is_file()

    if not rows and not has_meta_retro:
        return ('<div class="dash-section"><h2>Retros</h2>' + COMPILE_BUTTON
                 + '<p>No retros recorded yet.</p></div>')

    table_rows = []

    # Add meta-retro compile as first row if it exists
    if has_meta_retro:
        table_rows.append(
            '<tr class="retro-row meta-retro active"><td><span class="dash-pill info">compiled</span></td>'
            '<td><a href="/retro?meta=1" target="_blank">Meta-Retro Compile: 2026-12-15</a></td><td>AIAgentCoreRules</td><td>134</td></tr>'
        )
        active_set = True
    else:
        active_set = False

    for index, row in enumerate(rows):
        pill = ('<span class="dash-pill ask">%d pending</span>' % row["pending"] if row["pending"]
                else '<span class="dash-pill ok">done</span>')
        folder = html.escape(row["folder"], quote=True)
        table_rows.append(
            '<tr class="retro-row%s" data-folder="%s"><td>%s</td>'
            '<td><a href="/retro?folder=%s" target="_blank">%s</a></td><td>%s</td><td>%d</td></tr>'
            % (" active" if (index == 0 and not active_set) else "", folder, pill, folder, html.escape(row["title"]),
               html.escape(row["project"]), row["total"])
        )

    table = (
        '<table class="dash-table retro-list"><tr><th>Status</th><th>Retro</th><th>Project</th><th>Proposals</th></tr>'
        + ''.join(table_rows) + '</table>'
    )

    # Use meta-retro as default panel if it exists, otherwise use most recent session
    if has_meta_retro:
        panel = '<aside class="retro-panel"><iframe id="retro-frame" title="Retro" src="/retro?meta=1"></iframe></aside>'
    else:
        panel = '<aside class="retro-panel"><iframe id="retro-frame" title="Retro" src="/retro?folder=%s"></iframe></aside>' \
            % html.escape(rows[0]["folder"], quote=True)

    return (
        '<div class="dash-section retro-wrap"><h2>Retros (%d%s)</h2>%s'
        '<div class="retro-cols"><div class="retro-list-wrap">%s</div>%s</div></div>'
        % (len(rows) + (1 if has_meta_retro else 0), " + meta" if has_meta_retro else "",
           COMPILE_BUTTON, table, panel)
    )
