"""Current-usage banner: the account's plan rate-limits (perf_view's plan_usage.json capture),
shown above the dashboard's tab bar.

The dashboard aggregates every project dashboard_projects.known_roots() returns, but the plan
rate limits are account-wide, not per-project -- they are (re)written to <root>/GitIgnoreReports/
Sessions/plan_usage.json by whichever project's session last answered the statusline hook
(session_lifecycle.py's save_plan_usage), so repo_root's own capture is not necessarily the
freshest one. freshest_plan() picks the newest captured_at across every known root.

Rendered client-side by BANNER_SCRIPT below: a compact, single-row 5h/7d layout of its own
(distinct from review_server.py's perfCurrent(), which still renders the fuller stacked bars
on the Performance tab) -- this module only assembles the {"plan": ...} JSON the banner script
expects. Burn (token-spend tiles) is left to the Performance tab: computing it here would mean
re-scanning every known project's session transcripts on every poll just to show the two
plan-limit bars, which plan_usage.json alone already has.

To the right of the plan bars, the banner also shows a small card per one of the 5 most
recently started sessions (across every known root, same recency ordering perf_view.build_model
uses for the Performance tab's session table): total tokens and context size, abbreviated.
top_sessions() reuses perf_view's already-compiled session.json breakdowns (no transcript
re-parsing) -- see its docstring for why "health" falls back to a session-wide average rather
than a true per-turn trend.
"""
import statistics
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'doc-review'))
import perf_view  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dashboard_projects  # noqa: E402

REPORTS_SUBPATH = Path('GitIgnoreReports') / 'Sessions'

# Plan limits only move on an assistant reply with the status line, far slower than the dashboard's
# own 1 s tab-content poll (review_server.POLL_INTERVAL_MS) -- a separate, slower interval avoids
# re-reading every known root's plan_usage.json that often for data this stable.
BANNER_SCRIPT = """<script>
function usageBannerItem(plan, key, label) {
  const w = plan && plan.windows.find(function (x) { return x.key === key; });
  if (!w) return '<span class="usage-item empty">' + label + ' &ndash;</span>';
  const pct = Math.max(0, Math.min(100, w.used_percentage));
  const title = escapeHtml(w.label) + ' limit' + (w.resets_at
    ? ', resets ' + new Date(w.resets_at * 1000).toLocaleString(undefined, {weekday: 'short', hour: '2-digit', minute: '2-digit'})
    : '');
  return '<span class="usage-item' + (pct >= 80 ? ' high' : '') + '" title="' + title + '">'
    + '<span class="usage-label">' + label + '</span>'
    + '<span class="usage-bar"><span style="width:' + pct + '%"></span></span>'
    + '<span class="usage-pct">' + pct.toFixed(0) + '%</span></span>';
}
function formatCompactTokens(n) {
  if (n === null || n === undefined) return '–';
  const abs = Math.abs(n);
  if (abs >= 1e6) return (n / 1e6).toFixed(abs >= 1e7 ? 0 : 1) + 'M';
  if (abs >= 1e3) return (n / 1e3).toFixed(abs >= 1e5 ? 0 : 1) + 'K';
  return String(n);
}
function sessionCard(s) {
  const tt = formatCompactTokens(s.total_tokens);
  const ctx = s.context_used === null || s.context_used === undefined ? '–'
    : formatCompactTokens(s.context_used) + (s.context_max ? '/' + formatCompactTokens(s.context_max) : '');
  const label = escapeHtml((s.label || '').slice(0, 10));
  const title = escapeHtml(s.label || '') + ' — ' + tt + ' tokens total, ' + ctx + ' context'
    + (s.per_turn ? ', ~' + Math.round(s.per_turn).toLocaleString() + ' tok/turn avg' : '');
  return '<span class="usage-item session-card health-' + s.health + (s.active ? ' active' : '') + '" title="' + title + '">'
    + '<span class="usage-label">' + label + '</span>'
    + '<span class="session-stats">' + tt + ' | ' + ctx + '</span></span>';
}
function renderUsageBanner(current) {
  const target = document.getElementById('usage-banner');
  if (!target) return;
  try {
    const plan = current && current.plan;
    const planHtml = !plan || !plan.windows.length
      ? '<span class="usage-item empty" title="No plan-limit capture yet">usage: no data</span>'
      : usageBannerItem(plan, 'five_hour', '5h') + usageBannerItem(plan, 'seven_day', '7d');
    const sessions = (current && current.top_sessions) || [];
    const sessionsHtml = sessions.length ? '<span class="usage-sep"></span>' + sessions.map(sessionCard).join('') : '';
    target.innerHTML = planHtml + sessionsHtml;
  } catch (err) {
    target.innerHTML = '<div class="error">' + escapeHtml(err && err.message ? err.message : String(err)) + '</div>';
  }
}
async function pollUsageBanner() {
  try {
    const res = await fetch('/api/usage');
    const data = await res.json();
    renderUsageBanner(data.current);
  } catch (err) {
    // server unreachable mid-poll -- leave the last rendered banner in place
  }
}
document.addEventListener('DOMContentLoaded', function () {
  const header = document.querySelector('header');
  if (header && !document.getElementById('usage-banner')) {
    header.insertAdjacentHTML('afterend', '<div id="usage-banner"></div>');
  }
  pollUsageBanner();
  setInterval(pollUsageBanner, 30000);
});
</script>"""


def freshest_plan(repo_root: Path, now: Optional[float] = None) -> Optional[Dict]:
    """perf_view._plan()'s shape, from whichever known root's plan_usage.json has the latest
    captured_at -- or None when no known root has a capture yet."""
    now = time.time() if now is None else now
    best = None
    for root in dashboard_projects.known_roots(repo_root):
        plan_path = Path(root) / REPORTS_SUBPATH / perf_view.token_breakdown.PLAN_USAGE_FILE
        plan = perf_view._plan(plan_path, now)
        if plan is not None and (best is None or plan['captured_at'] > best['captured_at']):
            best = plan
    return best


def top_sessions(repo_root: Path, now: Optional[float] = None, limit: int = 5) -> List[Dict]:
    """The `limit` most recently started sessions across every known root, newest first (same
    ordering perf_view.build_model uses for the Performance tab's session table) -- each entry
    carries only what BANNER_SCRIPT's session cards need.

    No per-turn token trend is persisted anywhere (session.json only keeps a session-wide total
    and turn count); "health" is this average (perf_view's usage.per_turn) against the median
    average across every known session, which is a coarse stand-in for a real growth-rate curve.
    """
    now = time.time() if now is None else now
    sessions = []
    for root in dashboard_projects.known_roots(repo_root):
        reports_root = Path(root) / REPORTS_SUBPATH
        for state_path in perf_view._state_paths(reports_root):
            session = perf_view._session(state_path, now)
            if session is not None:
                sessions.append(session)
    sessions.sort(key=lambda session: session['sort_key'], reverse=True)
    per_turns = [session['usage']['per_turn'] for session in sessions if session['usage']['per_turn']]
    median_per_turn = statistics.median(per_turns) if per_turns else None
    result = []
    for session in sessions[:limit]:
        window = session['context_window'] or {}
        result.append({
            'label': session['title'] or session['id'],
            'total_tokens': session['total'] or session['usage']['total'] or 0,
            'context_used': window.get('used', session['last_context'] or None),
            'context_max': window.get('max'),
            'per_turn': session['usage']['per_turn'],
            'health': _health_tier(session['usage']['per_turn'], median_per_turn),
            'active': session['active'],
        })
    return result


def _health_tier(per_turn: Optional[float], median_per_turn: Optional[float]) -> str:
    """good/warn/bad by how far a session's average tokens-per-turn sits above the cross-session
    median -- 'unknown' when either side of the comparison has nothing to compare."""
    if not per_turn or not median_per_turn:
        return 'unknown'
    ratio = per_turn / median_per_turn
    if ratio >= 1.75:
        return 'bad'
    if ratio >= 1.1:
        return 'warn'
    return 'good'


def current_usage(repo_root: Path, now: Optional[float] = None) -> Dict:
    """{"plan": ..., "top_sessions": [...]} -- the shape BANNER_SCRIPT's client-side renderer expects."""
    now = time.time() if now is None else now
    return {'plan': freshest_plan(repo_root, now), 'top_sessions': top_sessions(repo_root, now)}
