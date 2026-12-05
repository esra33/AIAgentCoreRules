"""Tab 4: Session tracking / metrics.

Reads GitIgnoreReports/Sessions/*/session.json directly -- the lifecycle tool's own structured,
already-rendered output -- newest first, capped to the most recent MAX_SESSIONS so this tab's
per-poll rebuild stays cheap as session history grows. Active features come from
session_lifecycle.py's `features --json` (no file equivalent exists for that list). Links out
to session_analysis's full HTML meta-report rather than reimplementing its charts.
"""
import html
import json
import subprocess
import sys
from pathlib import Path

MAX_SESSIONS = 50


def session_dirs(repo_root):
    sessions_root = repo_root / 'GitIgnoreReports' / 'Sessions'
    if not sessions_root.is_dir():
        return []
    return sorted((p for p in sessions_root.iterdir() if p.is_dir()), key=lambda p: p.name, reverse=True)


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


def active_features(repo_root):
    script = repo_root / 'Tools' / 'session-lifecycle' / 'session_lifecycle.py'
    if not script.is_file():
        return []
    try:
        result = subprocess.run(
            [sys.executable, str(script), 'features', '--json'],
            cwd=repo_root, capture_output=True, text=True, timeout=10, check=True)
        return json.loads(result.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return []


def render_html(repo_root):
    all_dirs = session_dirs(repo_root)
    dirs = all_dirs[:MAX_SESSIONS]
    sessions = [s for s in (load_session(p) for p in dirs) if s]

    rows = []
    for session in sessions:
        inaccuracies = len(session.get('inaccuracies', []))
        iterations = len(session.get('iterations', []))
        rows.append(
            '<tr><td>' + html.escape(session.get('title') or session['folder']) + '</td><td>'
            + html.escape(session.get('lane') or '') + '</td><td>' + html.escape(session.get('work_type') or '')
            + '</td><td>' + html.escape((session.get('started_at') or '')[:16]) + '</td><td>'
            + str(inaccuracies) + '</td><td>' + str(iterations) + '</td></tr>'
        )
    shown_note = f' (showing {len(sessions)} most recent of {len(all_dirs)})' if len(all_dirs) > len(sessions) else ''
    sessions_table = (
        '<table class="dash-table"><tr><th>Title / folder</th><th>Lane</th><th>Work type</th>'
        '<th>Started</th><th>Inaccuracies</th><th>Iterations</th></tr>' + ''.join(rows) + '</table>'
        if rows else '<p>No sessions recorded yet.</p>'
    )

    features = active_features(repo_root)
    feature_rows = []
    for feature in features:
        name = str(feature.get('feature', ''))
        feature_rows.append(
            '<tr><td>' + html.escape(name) + '</td><td>'
            + html.escape(str(feature.get('status', ''))) + '</td><td>'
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

    return (
        '<div class="dash-section"><h2>Sessions' + shown_note + '</h2>' + sessions_table + report_hint + '</div>'
        + '<div class="dash-section"><h2>Active features (' + str(len(features)) + ')</h2>' + features_table + '</div>'
    )
