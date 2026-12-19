"""Tab 4: Session tracking / metrics.

Reads GitIgnoreReports/Sessions/*/session.json directly -- the lifecycle tool's own structured,
already-rendered output -- newest first, capped to the most recent MAX_SESSIONS so this tab's
per-poll rebuild stays cheap as session history grows. Active features come from
session_lifecycle.py's `features --json` (no file equivalent exists for that list). Links out
to session_analysis's full HTML meta-report rather than reimplementing its charts.

session_dirs() aggregates across every project dashboard_projects.known_roots() returns, not just
repo_root: the dashboard itself is framework-rooted (repo_root is always the AIAgentCoreRules
checkout), but Sessions are host-project-owned data, written under whichever project the engineer
was actually in (session_lifecycle.py's reports_root()). See dashboard_projects.py's module
docstring for the full story.
"""
import html
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'session-lifecycle'))
from resume_launch import active_features  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dashboard_projects  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'reporting'))
from report import badge  # noqa: E402

MAX_SESSIONS = 50


def status_badge(status):
    tones = {'paused': 'ask', 'blocked': 'deny', 'active': 'ok', 'ended': 'ok'}
    return badge(status, tones.get(str(status).lower(), ''))


def session_dirs(repo_root):
    dirs = []
    for root in dashboard_projects.known_roots(repo_root):
        root_sessions = Path(root) / 'GitIgnoreReports' / 'Sessions'
        if root_sessions.is_dir():
            dirs.extend(p for p in root_sessions.iterdir() if p.is_dir())
    return sorted(dirs, key=lambda p: p.name, reverse=True)


def load_session(path):
    session_path = path / 'session.json'
    if not session_path.is_file():
        return None
    try:
        data = json.loads(session_path.read_text())
    except (OSError, ValueError):
        return None
    data['folder'] = path.name
    data['has_metrics'] = (path / 'metrics.md').is_file()
    return data


def project_label(session):
    """Short display name for which project a session belongs to -- the basename of its recorded
    project_dir, so rows from different registered projects (and the framework checkout itself)
    are distinguishable in the aggregated table."""
    project_dir = session.get('project_dir')
    return Path(project_dir).name if project_dir else '—'


def render_html(repo_root):
    all_dirs = session_dirs(repo_root)
    dirs = all_dirs[:MAX_SESSIONS]
    sessions = [s for s in (load_session(p) for p in dirs) if s]

    rows = []
    for session in sessions:
        inaccuracies = len(session.get('inaccuracies', []))
        iterations = len(session.get('iterations', []))
        stable_id = hashlib.sha256(
            (str(session.get('project_dir') or '') + '\0' + session['folder']).encode('utf-8')
        ).hexdigest()[:16]
        rows.append(
            '<tr id="session-' + stable_id
            + '" data-inaccuracy-filter="' + ('with-issues' if inaccuracies else 'without-issues')
            + '" data-inaccuracies="' + str(inaccuracies) + '"><th scope="row">'
            + html.escape(session.get('title') or session['folder']) + '</th><td>'
            + html.escape(project_label(session)) + '</td><td>'
            + html.escape(session.get('lane') or '') + '</td><td>' + badge(session.get('work_type'))
            + '</td><td>' + status_badge('Ended' if session.get('ended_at') else 'In progress')
            + '</td><td>' + html.escape((session.get('started_at') or '')[:16]) + '</td><td>'
            + str(inaccuracies) + '</td><td>' + str(iterations) + '</td></tr>'
        )
    shown_note = f' (showing {len(sessions)} most recent of {len(all_dirs)})' if len(all_dirs) > len(sessions) else ''
    sessions_table = (
        '<p data-table-toolbar="session-table"><label>Filter sessions <select data-filter-field="inaccuracy-filter">'
        '<option value="">All sessions</option><option value="with-issues">With inaccuracies</option>'
        '<option value="without-issues">Without inaccuracies</option></select></label> '
        '<button type="button" data-table-reset>Reset</button> '
        '<span data-table-count="session-table" data-count-label="Sessions shown" aria-live="polite">'
        f'Sessions shown ({len(rows)})</span></p>'
        '<table class="dash-table" id="session-table" data-table="session-table"><thead><tr>'
        '<th scope="col">Title / folder</th><th scope="col">Project</th><th scope="col">Lane</th>'
        '<th scope="col">Work type</th><th scope="col">Status</th><th scope="col">Started</th>'
        '<th scope="col"><button type="button" class="dash-sort" data-sort-key="inaccuracies"'
        ' data-sort-type="number" data-sort-initial="desc">Inaccuracies</button></th>'
        '<th scope="col">Iterations</th></tr></thead><tbody>' + ''.join(rows) + '</tbody></table>'
        if rows else '<p>No sessions recorded yet.</p>'
    )
    refresh_paths = (
        '<p><button type="button" onclick="refreshDashboardPaths(this)">Refresh paths</button> '
        '<span class="copied" aria-live="polite"></span></p>'
    )

    features = active_features(repo_root)
    feature_rows = []
    for feature in features:
        name = str(feature.get('feature', ''))
        feature_rows.append(
            '<tr><td>' + html.escape(name) + '</td><td>'
            + status_badge(feature.get('status')) + '</td><td>'
            + html.escape(str(feature.get('phase_label', ''))) + '</td><td>'
            + html.escape(str(feature.get('next', ''))) + '</td><td>'
            + '<button type="button" class="resume-feature" data-feature="' + html.escape(name, quote=True)
            + '" onclick="resumeFeature(this)">Resume</button> <span class="copied" aria-live="polite"></span>'
            + '</td></tr>'
        )
    features_table = (
        '<table class="dash-table"><tr><th>Feature</th><th>Status</th><th>Phase</th><th>Next</th><th></th></tr>'
        + ''.join(feature_rows) + '</table>' if feature_rows
        else '<p>No active features.</p>'
    )

    report_tool = repo_root / 'Tools' / 'session-analysis' / 'session_meta_report.py'
    report_hint = (
        '<p>Full HTML analysis (token histograms, worst-performer rankings): run '
        '<code>python3 Tools/session-analysis/session_meta_report.py</code>.</p>'
        if report_tool.is_file() else ''
    )

    inaccuracies_total = sum(len(s.get('inaccuracies', [])) for s in sessions)
    global_note = (
        f'<p role="status">Recorded inaccuracies across all loaded sessions ({len(sessions)}): {inaccuracies_total}.</p>'
        if inaccuracies_total else ''
    )
    return (
        '<div class="dash-section"><h2>Sessions' + shown_note + '</h2>' + global_note
        + refresh_paths + sessions_table + report_hint + '</div>'
        + '<div class="dash-section"><h2>Active features (' + str(len(features)) + ')</h2>' + features_table + '</div>'
    )
